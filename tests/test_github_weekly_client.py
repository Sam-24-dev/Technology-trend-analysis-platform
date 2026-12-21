"""Test GitHub adapter through an in-memory session, without network access."""

import json

import pytest
import requests

from scripts.github_weekly_client import API, REPOSITORY, GitHubWeeklyClient
from scripts.publish_weekly_data import publish_weekly_data
from tests.test_weekly_publication_policy import BRANCH, MONDAY, SHA


class Response:
    def __init__(self, body, status=200, headers=None):
        self.body = json.dumps(body).encode()
        self.status_code = status
        self.headers = headers or {}
    def iter_content(self, chunk_size):
        yield self.body
    def close(self):
        pass


class FakeSession:
    def __init__(self):
        self.trust_env = True
        self.branches = {}
        self.prs = []
        self.calls = []
        self.repository_id = 10
        self.private = False
    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs.get("json")))
        assert url.startswith(API + "/repos/" + REPOSITORY)
        assert kwargs["allow_redirects"] is False and kwargs["stream"] is True
        suffix = url.removeprefix(API + "/repos/" + REPOSITORY)
        if method == "GET" and suffix == "":
            return Response({"id": self.repository_id, "full_name": REPOSITORY, "private": self.private})
        if method == "GET" and suffix == "/actions/workflows/etl_semanal.yml":
            return Response({"id": 20, "path": ".github/workflows/etl_semanal.yml", "state": "active"})
        if method == "GET" and suffix == "/branches?per_page=100&page=1":
            return Response([{"name": name, "commit": {"sha": sha}} for name, sha in self.branches.items()])
        if method == "GET" and suffix == "/pulls?state=all&per_page=100&page=1":
            return Response(self.prs)
        if method == "POST" and suffix == "/git/refs":
            item = kwargs["json"]
            name = item["ref"].removeprefix("refs/heads/")
            if name in self.branches:
                return Response({}, 422)
            self.branches[name] = item["sha"]
            return Response({}, 201)
        if method == "POST" and suffix == "/pulls":
            item = kwargs["json"]
            self.prs.append({"number": 1, "state": "open", "merged_at": None,
                "head": {"ref": item["head"], "sha": self.branches[item["head"]], "repo": {"id": 10}},
                "base": {"ref": item["base"], "repo": {"id": 10}}})
            return Response({}, 201)
        raise AssertionError("Unexpected API route")


@pytest.fixture
def client():
    session = FakeSession()
    instance = GitHubWeeklyClient(repository=REPOSITORY, repository_id=10, token="synthetic-token", session=session)
    return instance, session


def test_in_memory_end_to_end_reconciles_one_pr(client):
    instance, session = client
    args = {"run_started_utc": MONDAY, "candidate_sha": SHA, "repository_id": 10, "verify": lambda: True}
    assert publish_weekly_data(instance, **args)["number"] == 1
    assert publish_weekly_data(instance, **args)["number"] == 1
    writes = [(method, url) for method, url, _ in session.calls if method == "POST"]
    assert len(writes) == 2 and session.branches == {BRANCH: SHA} and len(session.prs) == 1


@pytest.mark.parametrize("state", ["open", "closed"])
def test_foreign_weekly_pull_requests_do_not_block_own_publication(client, state):
    instance, session = client
    session.prs.append({"number": 9, "state": state, "merged_at": None,
        "head": {"ref": BRANCH, "sha": SHA, "repo": {"id": 11}},
        "base": {"ref": "main", "repo": {"id": 10}}})
    result = publish_weekly_data(instance, run_started_utc=MONDAY, candidate_sha=SHA,
                                 repository_id=10, verify=lambda: True)
    assert result["number"] == 1
    assert session.branches == {BRANCH: SHA}


def test_unknown_weekly_head_repository_does_not_silently_pass(client):
    instance, session = client
    session.prs.append({"number": 9, "state": "open", "merged_at": None,
        "head": {"ref": BRANCH, "sha": SHA, "repo": None},
        "base": {"ref": "main", "repo": {"id": 10}}})
    with pytest.raises((ValueError, TypeError)):
        instance.inventory()


def test_workflow_identity_is_read_from_control_plane(client):
    instance, _ = client
    assert instance.weekly_workflow_id() == 20


@pytest.mark.parametrize("bad", [
    {"id": True, "path": ".github/workflows/etl_semanal.yml", "state": "active"},
    {"id": 20, "path": ".github/workflows/other.yml", "state": "active"},
    {"id": 20, "path": ".github/workflows/etl_semanal.yml", "state": "disabled_manually"},
])
def test_wrong_producer_workflow_is_rejected(client, monkeypatch, bad):
    instance, session = client
    original = session.request
    def request(method, url, **kwargs):
        if url.endswith("/actions/workflows/etl_semanal.yml"):
            return Response(bad)
        return original(method, url, **kwargs)
    monkeypatch.setattr(session, "request", request)
    with pytest.raises(ValueError, match="workflow identity"):
        instance.weekly_workflow_id()


@pytest.mark.parametrize("change", ["id", "private"])
def test_repository_drift_prevents_writes(client, change):
    instance, session = client
    if change == "id":
        session.repository_id = 11
    else:
        session.private = True
    with pytest.raises(ValueError, match="identity or public"):
        instance.create_branch_if_absent(BRANCH, SHA)
    assert not any(method == "POST" for method, _, _ in session.calls)


def test_wrong_repository_and_direct_main_are_rejected(client):
    instance, session = client
    with pytest.raises(ValueError):
        GitHubWeeklyClient(repository="attacker/repo", repository_id=10, token="synthetic", session=session)
    with pytest.raises(ValueError, match="non-weekly"):
        instance.create_branch_if_absent("main", SHA)
    with pytest.raises(ValueError, match="unexpected"):
        instance.create_pull_request(BRANCH, "other")
    assert not session.calls


def test_transport_only_allows_expected_admission_paths(client):
    instance, session = client
    with pytest.raises(ValueError, match="Unsupported"):
        instance.transport("/repos/attacker/repo/actions/runs/1")
    with pytest.raises(ValueError, match="Unsupported"):
        instance.transport("/repos/" + REPOSITORY + "/actions/runs/1?token=private")
    assert not session.calls


def test_inventory_reads_every_linked_page(client, monkeypatch):
    instance, session = client
    calls = []
    def request(method, url, **kwargs):
        calls.append(url)
        if url.endswith("page=1"):
            next_url = url.removesuffix("page=1") + "page=2"
            return Response([{"name": "main"}], headers={"Link": f'<{next_url}>; rel="next"'})
        return Response([{"name": BRANCH, "commit": {"sha": SHA}}])
    monkeypatch.setattr(session, "request", request)
    rows = instance._pages("/branches")
    assert len(rows) == 2 and len(calls) == 2


@pytest.mark.parametrize("suffix", ['; rel="next"; title="next"', '; rel=next', '; rel="other"'])
def test_malformed_next_link_cannot_hide_an_existing_pr(client, monkeypatch, suffix):
    instance, session = client
    url = API + "/repos/" + REPOSITORY + "/pulls?state=all&per_page=100&page=2"
    monkeypatch.setattr(session, "request", lambda *a, **kw: Response([], headers={"Link": f"<{url}>{suffix}"}))
    with pytest.raises(ValueError, match="pagination"):
        instance._pages("/pulls", query="?state=all")


def test_stream_error_is_sanitized_and_closed(client, monkeypatch):
    instance, session = client
    class BrokenResponse(Response):
        def __init__(self):
            super().__init__({})
            self.closed = False
        def iter_content(self, chunk_size):
            raise requests.exceptions.ConnectionError("synthetic-sensitive-value")
        def close(self):
            self.closed = True
    broken = BrokenResponse()
    monkeypatch.setattr(session, "request", lambda *a, **kw: broken)
    with pytest.raises(OSError, match="response stream failed") as exc:
        instance._request("GET", instance._root)
    assert "synthetic-sensitive-value" not in str(exc.value)
    assert broken.closed


@pytest.mark.parametrize("method,status", [("GET", 201), ("GET", 204), ("POST", 200), ("POST", 302)])
def test_unexpected_http_status_cannot_be_treated_as_success(client, monkeypatch, method, status):
    instance, session = client
    monkeypatch.setattr(session, "request", lambda *a, **kw: Response({}, status))
    with pytest.raises(OSError, match="unsuccessful status"):
        instance._request(method, instance._root)


def test_artifact_download_never_forwards_token_to_storage(monkeypatch):
    api, storage = FakeSession(), requests.Session()
    instance = GitHubWeeklyClient(repository=REPOSITORY, repository_id=10, token="synthetic-token",
                                  session=api, storage_session=storage)
    original = api.request
    def api_request(method, url, **kwargs):
        if url.endswith("/actions/artifacts/101/zip"):
            assert kwargs["headers"]["Authorization"] == "Bearer synthetic-token"
            return Response({}, 302, {"Location": "https://example.blob.core.windows.net/archive?sig=synthetic"})
        return original(method, url, **kwargs)
    def storage_request(prepared, **kwargs):
        assert prepared.method == "GET" and kwargs["allow_redirects"] is False
        assert "Authorization" not in prepared.headers and "Cookie" not in prepared.headers
        assert kwargs["proxies"] == {} and kwargs["verify"] is True
        return Response({"synthetic": True})
    monkeypatch.setattr(api, "request", api_request)
    monkeypatch.setattr(storage, "send", storage_request)
    assert instance.download_artifact(101) == b'{"synthetic": true}'


def test_exact_job_log_uses_separate_credential_free_storage(monkeypatch):
    api, storage = FakeSession(), requests.Session()
    instance = GitHubWeeklyClient(repository=REPOSITORY, repository_id=10, token="synthetic-token",
                                  session=api, storage_session=storage)
    original = api.request
    def api_request(method, url, **kwargs):
        if url.endswith("/actions/jobs/42/logs"):
            return Response({}, 302, {"Location": "https://example.blob.core.windows.net/job-log?sig=synthetic"})
        return original(method, url, **kwargs)
    def storage_send(prepared, **kwargs):
        assert "Authorization" not in prepared.headers and "Cookie" not in prepared.headers
        assert kwargs["proxies"] == {} and kwargs["allow_redirects"] is False
        return Response({"synthetic": "job log"})
    monkeypatch.setattr(api, "request", api_request)
    monkeypatch.setattr(storage, "send", storage_send)
    assert instance.download_job_log(42) == b'{"synthetic": "job log"}'


@pytest.mark.parametrize("location", ["http://example.blob.core.windows.net/a",
    "https://attacker.invalid/a", "https://user@example.blob.core.windows.net/a",
    "https://example.blob.core.windows.net.evil.invalid/a", "https://example.blob.core.windows.net/a#fragment"])
def test_untrusted_artifact_redirect_is_never_followed(monkeypatch, location):
    api, storage = FakeSession(), requests.Session()
    instance = GitHubWeeklyClient(repository=REPOSITORY, repository_id=10, token="synthetic-token",
                                  session=api, storage_session=storage)
    original = api.request
    def request(method, url, **kwargs):
        if url.endswith("/actions/artifacts/101/zip"):
            return Response({}, 302, {"Location": location})
        return original(method, url, **kwargs)
    monkeypatch.setattr(api, "request", request)
    monkeypatch.setattr(storage, "send", lambda *a, **kw: pytest.fail("Storage must not be contacted"))
    with pytest.raises(ValueError, match="Untrusted"):
        instance.download_artifact(101)


@pytest.mark.parametrize("credential", ["authorization", "auth", "cookie"])
def test_storage_session_credentials_are_rejected_before_send(monkeypatch, credential):
    api, storage = FakeSession(), requests.Session()
    instance = GitHubWeeklyClient(repository=REPOSITORY, repository_id=10, token="synthetic-token",
                                  session=api, storage_session=storage)
    if credential == "authorization":
        storage.headers["Authorization"] = "Bearer synthetic-storage-secret"
    elif credential == "auth":
        storage.auth = ("synthetic-user", "synthetic-password")
    else:
        storage.cookies.set("synthetic", "secret", domain="example.blob.core.windows.net", path="/")
    original = api.request
    def request(method, url, **kwargs):
        if url.endswith("/actions/artifacts/101/zip"):
            return Response({}, 302, {"Location": "https://example.blob.core.windows.net/archive"})
        return original(method, url, **kwargs)
    monkeypatch.setattr(api, "request", request)
    monkeypatch.setattr(storage, "send", lambda *a, **kw: pytest.fail("Storage must not be contacted"))
    with pytest.raises(ValueError, match="contains credentials"):
        instance.download_artifact(101)
