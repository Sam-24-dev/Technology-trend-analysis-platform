"""Minimal authenticated GitHub REST adapter for weekly data publication.

The caller supplies a short-lived installation token; this adapter never creates
an app, obtains credentials, deploys data, or reads credentials from the host.
"""

import json
import re
from urllib.parse import urlsplit

import requests

from scripts.check_etl_run_admission import _unique
from scripts.weekly_publication_policy import BRANCH_PREFIX

API = "https://api.github.com"
REPOSITORY = "Sam-24-dev/Technology-trend-analysis-platform"
SHA = re.compile(r"[0-9a-f]{40}")
MAX_RESPONSE = 8 * 1024 * 1024


class GitHubWeeklyClient:
    """Use only the exact authorized repository and bounded API responses."""

    def __init__(self, *, repository, repository_id, token, session=None, storage_session=None):
        if (repository != REPOSITORY
                or type(repository_id) is not int or repository_id <= 0
                or not isinstance(token, str) or not token or "\n" in token or "\r" in token):
            raise ValueError("Invalid GitHub client configuration")
        self.repository = repository
        self.repository_id = repository_id
        self._token = token
        self._session = session if session is not None else requests.Session()
        self._session.trust_env = False
        self._storage = storage_session if storage_session is not None else requests.Session()
        self._storage.trust_env = False
        self._root = f"/repos/{repository}"

    def _request(self, method, path, payload=None):
        if (method not in ("GET", "POST") or (path != self._root and not path.startswith(self._root + "/"))
                or "#" in path or "\\" in path or ".." in path or "%" in path):
            raise ValueError("Unsafe GitHub API path")
        try:
            response = self._session.request(method, API + path, json=payload,
                headers={"Authorization": "Bearer " + self._token, "Accept": "application/vnd.github+json",
                         "X-GitHub-Api-Version": "2022-11-28"}, timeout=30, allow_redirects=False, stream=True)
        except requests.exceptions.RequestException:
            raise OSError("GitHub API request failed") from None
        try:
            if type(response.status_code) is not int or response.status_code != (200 if method == "GET" else 201):
                raise OSError("GitHub API returned an unsuccessful status")
            chunks, size = [], 0
            for chunk in response.iter_content(chunk_size=65536):
                if not isinstance(chunk, bytes):
                    raise TypeError("Invalid GitHub response body")
                size += len(chunk)
                if size > MAX_RESPONSE:
                    raise ValueError("GitHub response exceeds the size limit")
                chunks.append(chunk)
            return b"".join(chunks), dict(response.headers)
        except requests.exceptions.RequestException:
            raise OSError("GitHub API response stream failed") from None
        finally:
            response.close()

    def transport(self, path):
        """Return raw JSON for the existing exact-attempt admission validator."""
        prefix = re.escape(self._root)
        if not re.fullmatch(prefix + r"/actions/runs/[1-9][0-9]*(?:/attempts/[1-9][0-9]*(?:/jobs)?|/artifacts)?"
                            r"(?:\?per_page=100&page=(?:[1-9]|10))?", path):
            raise ValueError("Unsupported admission API path")
        body, headers = self._request("GET", path)
        return 200, body, headers

    def download_artifact(self, artifact_id):
        """Download a bounded ZIP without forwarding the API token to storage."""
        if type(artifact_id) is not int or artifact_id <= 0:
            raise ValueError("Invalid artifact identity")
        return self._download_redirect(f"/actions/artifacts/{artifact_id}/zip", 64 * 1024 * 1024)

    def download_job_log(self, job_id):
        """Download the bounded log of a caller-authenticated exact source job."""
        if type(job_id) is not int or job_id <= 0:
            raise ValueError("Invalid job identity")
        return self._download_redirect(f"/actions/jobs/{job_id}/logs", 8 * 1024 * 1024)

    def _download_redirect(self, path, max_bytes):
        self._check_repository()
        url = API + self._root + path
        try:
            response = self._session.request("GET", url, headers={"Authorization": "Bearer " + self._token,
                "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"},
                timeout=30, allow_redirects=False, stream=True)
        except requests.exceptions.RequestException:
            raise OSError("GitHub artifact request failed") from None
        try:
            if type(response.status_code) is not int or response.status_code != 302:
                raise OSError("GitHub artifact redirect was not returned")
            location = response.headers.get("Location")
            if not isinstance(location, str):
                raise TypeError("Invalid artifact storage redirect")
            parsed = urlsplit(location)
            host = parsed.hostname or ""
            if (parsed.scheme != "https" or parsed.username is not None or parsed.password is not None
                    or parsed.port not in (None, 443) or parsed.fragment
                    or not host.endswith((".blob.core.windows.net", ".actions.githubusercontent.com"))):
                raise ValueError("Untrusted artifact storage redirect")
        finally:
            response.close()
        try:
            request = requests.Request("GET", location, headers={"Accept": "application/octet-stream"})
            prepared = self._storage.prepare_request(request)
            if any(name in prepared.headers for name in ("Authorization", "Cookie", "Proxy-Authorization")):
                raise ValueError("Artifact storage session contains credentials")
            response = self._storage.send(prepared, timeout=60, allow_redirects=False, stream=True,
                                          proxies={}, verify=True, cert=None)
            try:
                if type(response.status_code) is not int or response.status_code != 200:
                    raise OSError("Artifact storage request failed")
                chunks, size = [], 0
                for chunk in response.iter_content(chunk_size=65536):
                    if not isinstance(chunk, bytes):
                        raise TypeError("Invalid artifact body")
                    size += len(chunk)
                    if size > max_bytes:
                        raise ValueError("GitHub download exceeds the size limit")
                    chunks.append(chunk)
                return b"".join(chunks)
            finally:
                response.close()
        except requests.exceptions.RequestException:
            raise OSError("Artifact storage transport failed") from None

    def _pages(self, path, *, query=""):
        rows, seen, last = [], set(), None
        joiner = "&" if query else "?"
        # GitHub links the pages of a long list as /repositories/<id> instead of
        # /repos/<owner>/<name>. Links are only validated, never followed: every
        # request is built from self._root.
        prefixes = tuple(API + base + path + query + joiner + "per_page=100&page="
                         for base in (self._root, f"/repositories/{self.repository_id}"))
        for page in range(1, 11):
            request_path = self._root + path + query + joiner + f"per_page=100&page={page}"
            body, headers = self._request("GET", request_path)
            batch = json.loads(body, object_pairs_hook=_unique)
            if not isinstance(batch, list) or len(batch) > 100:
                raise ValueError("Invalid GitHub inventory page")
            # A repeated item means the pages overlap or one was served again, so others may be unread.
            for row in batch:
                identity = row.get("number", row.get("name")) if isinstance(row, dict) else None
                if not isinstance(identity, (int, str)) or identity in seen:
                    raise ValueError("Repeated or unidentified GitHub inventory item")
                seen.add(identity)
            rows.extend(batch)
            link = next((value for key, value in headers.items() if key.lower() == "link"), "")
            links = {}
            for part in link.split(","):
                if not part.strip():
                    continue
                match = re.fullmatch(r'\s*<([^>]+)>;\s*rel="(next|prev|first|last)"\s*', part)
                if match is None:
                    raise ValueError("Invalid GitHub pagination")
                url, relation = match.groups()
                number = next((url[len(prefix):] for prefix in prefixes if url.startswith(prefix)), "")
                if not re.fullmatch(r"[1-9][0-9]*", number) or relation in links:
                    raise ValueError("Unsafe or ambiguous GitHub pagination")
                links[relation] = int(number)
            # GitHub may omit "last", but once announced it must hold for every later page.
            if "last" in links:
                if last not in (None, links["last"]):
                    raise ValueError("Inconsistent GitHub pagination")
                last = links["last"]
            if not batch and (page > 1 or "next" in links):
                raise ValueError("Incomplete GitHub pagination")
            if "next" not in links:
                if last not in (None, page):
                    raise ValueError("Incomplete GitHub pagination")
                return rows
            if links["next"] != page + 1:
                raise ValueError("Unsafe GitHub pagination")
        raise ValueError("GitHub inventory page limit exceeded")

    def _check_repository(self):
        body, _ = self._request("GET", self._root)
        repository = json.loads(body, object_pairs_hook=_unique)
        if (not isinstance(repository, dict) or type(repository.get("id")) is not int
                or repository["id"] != self.repository_id or repository.get("full_name") != self.repository
                or repository.get("private") is not False):
            raise ValueError("GitHub repository identity or public status changed")

    def weekly_workflow_id(self):
        """Resolve the producer workflow through the authenticated control plane."""
        self._check_repository()
        body, _ = self._request("GET", self._root + "/actions/workflows/etl_semanal.yml")
        workflow = json.loads(body, object_pairs_hook=_unique)
        if (not isinstance(workflow, dict) or type(workflow.get("id")) is not int or workflow["id"] <= 0
                or workflow.get("path") != ".github/workflows/etl_semanal.yml"
                or workflow.get("state") != "active"):
            raise ValueError("Unexpected weekly workflow identity or state")
        return workflow["id"]

    def inventory(self):
        self._check_repository()
        branches = {}
        for entry in self._pages("/branches"):
            if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                raise TypeError("Invalid GitHub branch")
            name = entry["name"]
            if name.startswith(BRANCH_PREFIX):
                commit = entry.get("commit")
                sha = commit.get("sha") if isinstance(commit, dict) else None
                if name in branches or not isinstance(sha, str) or not SHA.fullmatch(sha):
                    raise ValueError("Invalid weekly branch identity")
                branches[name] = sha
        pull_requests = []
        for item in self._pages("/pulls", query="?state=all"):
            if not isinstance(item, dict) or not isinstance(item.get("head"), dict):
                raise TypeError("Invalid GitHub pull request")
            head = item["head"]
            if not isinstance(head.get("ref"), str) or not head["ref"].startswith(BRANCH_PREFIX):
                continue
            base = item.get("base")
            head_repo = head.get("repo")
            base_repo = base.get("repo") if isinstance(base, dict) else None
            if not isinstance(head_repo, dict) or not isinstance(base_repo, dict):
                raise TypeError("Weekly pull request repository is unavailable")
            if type(head_repo.get("id")) is not int or type(base_repo.get("id")) is not int:
                raise TypeError("Weekly pull request repository identity is invalid")
            if base_repo["id"] != self.repository_id:
                raise ValueError("Weekly pull request base repository differs")
            if head_repo["id"] != self.repository_id:
                continue
            state = "merged" if item.get("merged_at") is not None else item.get("state")
            pull_requests.append({"number": item.get("number"), "branch": head["ref"],
                "base": base.get("ref"), "head": head.get("sha"), "state": state,
                "head_repository_id": head_repo.get("id"), "base_repository_id": base_repo.get("id")})
        return {"branches": branches, "pull_requests": pull_requests}

    def create_branch_if_absent(self, branch, sha):
        if not re.fullmatch(re.escape(BRANCH_PREFIX) + r"[0-9]{4}-[0-9]{2}-[0-9]{2}", branch):
            raise ValueError("Refusing non-weekly branch")
        if not isinstance(sha, str) or not SHA.fullmatch(sha):
            raise ValueError("Invalid candidate commit")
        self._check_repository()
        self._request("POST", self._root + "/git/refs", {"ref": "refs/heads/" + branch, "sha": sha})

    def create_pull_request(self, branch, base):
        if not re.fullmatch(re.escape(BRANCH_PREFIX) + r"[0-9]{4}-[0-9]{2}-[0-9]{2}", branch) or base != "main":
            raise ValueError("Refusing unexpected pull request refs")
        self._check_repository()
        self._request("POST", self._root + "/pulls", {"head": branch, "base": base,
            "title": "data: weekly technology trends update", "body": "Automated data update; review checks before merging."})
