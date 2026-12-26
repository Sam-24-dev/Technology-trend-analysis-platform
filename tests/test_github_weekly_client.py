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


class PagedSession:
    """Serve a repository list the way GitHub links its pages."""

    def __init__(self, items, repository_id=10, form="id"):
        self.items, self.repository_id, self.form, self.calls = items, repository_id, form, []
        self.trust_env = True

    def request(self, method, url, **kwargs):
        assert method == "GET" and kwargs["allow_redirects"] is False
        self.calls.append(url)
        stem, page = url.rsplit("&page=", 1)
        page, pages = int(page), max(1, -(-len(self.items) // 100))
        if self.form == "id":
            stem = stem.replace("/repos/" + REPOSITORY, f"/repositories/{self.repository_id}")
        links = [f'<{stem}&page={number}>; rel="{relation}"' for relation, number, present in (
            ("prev", page - 1, page > 1), ("next", page + 1, page < pages),
            ("last", pages, page < pages), ("first", 1, page > 1)) if present]
        headers = {"Link": ", ".join(links)} if links else {}
        return Response(self.items[(page - 1) * 100:page * 100], headers=headers)


def paged_client(session):
    return GitHubWeeklyClient(repository=REPOSITORY, repository_id=session.repository_id,
                              token="synthetic-token", session=session)


@pytest.mark.parametrize("form", ["id", "name"])
@pytest.mark.parametrize("total", [0, 100, 101, 200, 250])
@pytest.mark.parametrize("path,query", [("/pulls", "?state=all"), ("/branches", "")])
def test_every_page_is_read_with_canonical_requests(path, query, total, form):
    session = PagedSession([{"number": number} for number in range(total)], form=form)
    assert paged_client(session)._pages(path, query=query) == session.items
    joiner = "&" if query else "?"
    assert session.calls == [f"{API}/repos/{REPOSITORY}{path}{query}{joiner}per_page=100&page={page}"
                             for page in range(1, max(1, -(-total // 100)) + 1)]


# Link header recorded from GitHub for the first page of this repository's pull requests.
RECORDED = ('<https://api.github.com/repositories/1123042169/pulls?state=all&per_page=100&page=2>; rel="next", '
            '<https://api.github.com/repositories/1123042169/pulls?state=all&per_page=100&page=2>; rel="last"')


def test_recorded_github_link_header_is_followed(monkeypatch):
    session = PagedSession([], repository_id=1123042169)
    pages = [Response([{"number": 2}], headers={"Link": RECORDED}), Response([{"number": 1}])]
    monkeypatch.setattr(session, "request", lambda *args, **kwargs: pages.pop(0))
    assert paged_client(session)._pages("/pulls", query="?state=all") == [{"number": 2}, {"number": 1}]


NEXT = f"{API}/repositories/10/pulls?state=all&per_page=100&page=2"


def linked(url, relation="next"):
    return f'<{url}>; rel="{relation}"'


@pytest.mark.parametrize("link", [
    linked(NEXT.replace("/10/", "/11/")),
    linked(NEXT.replace("api.github.com", "api.github.com.example.org")),
    linked(NEXT.replace("api.github.com", "user@api.github.com")),
    linked(NEXT.replace("https:", "http:")),
    linked(f"{API}/repos/attacker/repo/pulls?state=all&per_page=100&page=2"),
    linked(NEXT.replace("/pulls", "/issues")),
    linked(NEXT.replace("state=all", "state=open")),
    linked(NEXT.replace("?state=all&", "?")),
    linked(NEXT + "&access=1"),
    linked(NEXT + "#fragment"),
    linked(NEXT[:-1] + "0"),
    linked(NEXT[:-1] + "1"),
    linked(NEXT[:-1] + "3"),
    linked(NEXT[:-1] + "02"),
    linked(NEXT) + ", " + linked(NEXT),
    linked(NEXT[:-1] + "4", "last"),
    linked(NEXT.replace("/10/", "/11/"), "last"),
])
def test_untrusted_or_ambiguous_links_are_rejected_without_following_them(monkeypatch, link):
    session, calls = PagedSession([]), []
    def request(method, url, **kwargs):
        calls.append(url)
        return Response([{"number": len(calls)}], headers={"Link": link} if len(calls) == 1 else {})
    monkeypatch.setattr(session, "request", request)
    with pytest.raises(ValueError, match="pagination") as raised:
        paged_client(session)._pages("/pulls", query="?state=all")
    assert len(calls) == 1 and "synthetic-token" not in str(raised.value)


def test_a_page_served_twice_is_rejected(monkeypatch):
    session = PagedSession([{"number": 1}])
    pages = [Response([{"number": 1}], headers={"Link": linked(NEXT)}), Response([{"number": 1}])]
    monkeypatch.setattr(session, "request", lambda *args, **kwargs: pages.pop(0))
    with pytest.raises(ValueError, match="Repeated"):
        paged_client(session)._pages("/pulls", query="?state=all")


def test_page_limit_is_still_enforced():
    session = PagedSession([{"number": number} for number in range(1001)])
    with pytest.raises(ValueError, match="page limit"):
        paged_client(session)._pages("/pulls", query="?state=all")
    assert len(session.calls) == 10


def test_inventory_finds_a_weekly_pull_request_past_the_first_page(monkeypatch):
    repo = {"id": 10, "full_name": REPOSITORY, "private": False}
    other = [{"number": n, "state": "closed", "merged_at": None, "head": {"ref": f"feat/{n}"}} for n in range(120)]
    weekly = {"number": 500, "state": "open", "merged_at": None, "base": {"ref": "main", "repo": {"id": 10}},
              "head": {"ref": BRANCH, "sha": SHA, "repo": {"id": 10}}}
    session = PagedSession(other + [weekly])
    paged = session.request
    def request(method, url, **kwargs):
        if url.endswith("/repos/" + REPOSITORY):
            return Response(repo)
        return Response([]) if "/branches?" in url else paged(method, url, **kwargs)
    monkeypatch.setattr(session, "request", request)
    assert [pr["number"] for pr in paged_client(session).inventory()["pull_requests"]] == [500]


def page_link(**relations):
    return {"Link": ", ".join(linked(NEXT[:-1] + str(number), rel) for rel, number in relations.items())}


def numbered(start, stop):
    return [{"number": number} for number in range(start, stop)]


def serve(session, monkeypatch, pages):
    queue = [Response(rows, headers=headers) for rows, headers in pages]
    monkeypatch.setattr(session, "request", lambda *args, **kwargs: queue.pop(0))


FIRST = (numbered(0, 100), page_link(next=2, last=3))


@pytest.mark.parametrize("pages", [
    [FIRST, (numbered(100, 145), {})],
    [FIRST, (numbered(100, 200), {})],
    [FIRST, (numbered(100, 145), page_link(prev=1, first=1))],
    [FIRST, (numbered(100, 200), page_link(next=3, last=4)), (numbered(200, 300), page_link(next=4, last=4)),
     (numbered(300, 310), {})],
    [FIRST, (numbered(100, 145), page_link(last=2))],
    [(numbered(0, 100), page_link(next=2, last=1)), (numbered(100, 145), {})],
    [(numbered(0, 100), page_link(next=2)), ([], {})],
    [(numbered(0, 100), page_link(next=2, last=2)), ([], page_link(prev=1, first=1))],
    [FIRST, (numbered(100, 200), page_link(next=3, last=3)), (numbered(0, 100), page_link(prev=2, first=1))],
    [(numbered(0, 100), page_link(next=2, last=2)), (numbered(99, 145), page_link(prev=1, first=1))],
    [([{"number": 1}, {"number": 1}], {})],
    [([{"name": "main"}], page_link(next=2)), ([{"name": "main"}], {})],
    [([{"state": "open"}], {})],
    [([], page_link(next=2)), (numbered(0, 45), {})],
    [(numbered(0, 100), page_link(next=2)), (numbered(100, 200), page_link(next=3, last=4)), (numbered(200, 245), {})],
    [(["main"], {})],
    [(numbered(0, 101), {})],
], ids=["last-3-short-page-2-without-link", "last-3-full-page-2-without-link", "last-3-ends-at-2",
        "last-grows", "last-shrinks", "next-beyond-last", "empty-next-page", "empty-announced-last-page",
        "first-page-served-again", "row-repeated-across-pages", "row-repeated-within-page",
        "branch-repeated-across-pages", "row-without-identity", "empty-first-page-with-next",
        "last-announced-after-page-1", "row-not-an-object", "oversized-page"])
def test_incomplete_or_contradictory_inventory_is_rejected(monkeypatch, pages):
    session = PagedSession([])
    serve(session, monkeypatch, pages)
    with pytest.raises(ValueError, match="pagination|inventory"):
        paged_client(session)._pages("/pulls", query="?state=all")


def test_last_is_not_required_when_github_omits_it(monkeypatch):
    session = PagedSession([])
    serve(session, monkeypatch, [(numbered(0, 100), page_link(next=2)), (numbered(100, 200), page_link(next=3)),
                                 (numbered(200, 201), page_link(prev=2, first=1))])
    assert paged_client(session)._pages("/pulls", query="?state=all") == numbered(0, 201)


def test_incomplete_inventory_prevents_every_publication_write(client, monkeypatch):
    instance, session = client
    served = session.request
    def request(method, url, **kwargs):
        if method == "GET" and "/pulls?state=all" in url:
            next_url = url.removesuffix("page=1") + "page="
            header = f'<{next_url}2>; rel="next", <{next_url}3>; rel="last"'
            return Response(numbered(0, 100), headers={"Link": header}) if url.endswith("page=1") else Response([])
        return served(method, url, **kwargs)
    monkeypatch.setattr(session, "request", request)
    with pytest.raises(ValueError, match="pagination"):
        publish_weekly_data(instance, run_started_utc=MONDAY, candidate_sha=SHA, repository_id=10,
                            verify=lambda: True)
    assert not [call for call in session.calls if call[0] == "POST"]
    assert not session.branches and not session.prs
