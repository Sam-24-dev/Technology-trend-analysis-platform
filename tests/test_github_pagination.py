"""Complete GitHub pagination against a synthetic API with the real endpoint limits."""

from urllib.parse import parse_qsl, urlencode, urlsplit

import github_etl
import pytest
import requests
from exceptions import ETLExtractionError

API = "https://api.github.com"


class Reply:
    def __init__(self, payload, status=200, headers=None):
        self.payload, self.status_code, self.headers = payload, status, headers or {}
        self.text = str(payload)

    def json(self):
        return self.payload


def release(identity, published):
    """One record carrying both the REST and the GraphQL spelling."""
    return {"id": identity, "published_at": published, "publishedAt": published}


class FakeGitHub:
    """Commits follow Link headers; REST releases stop at 1,000; GraphQL uses cursors."""

    def __init__(self, commits=0, releases=0):
        day = github_etl.FECHA_FIN_STR + "T00:00:00Z"
        self.commits = [{"sha": f"{i:040x}", "author": {"login": f"user{i % 37}"},
                         "commit": {"author": {"date": day}, "committer": {"date": day}}}
                        for i in range(commits)]
        # Every fifth release predates the window, so no ordering shortcut can be right.
        self.releases = [release(f"R{i}", "2000-01-01T00:00:00Z" if i % 5 == 0 else day)
                         for i in range(releases)]
        self.calls, self.sleeps, self.fault = [], [], None

    def get(self, url, headers=None, params=None, timeout=None):
        parts = urlsplit(url)
        query = dict(parse_qsl(parts.query)) | {k: str(v) for k, v in (params or {}).items()}
        self.calls.append((parts.netloc, parts.path, query))
        if parts.path == "/search/issues":
            return Reply({"total_count": 0, "incomplete_results": False, "items": []})
        kind = parts.path.rsplit("/", 1)[1]
        size, page = int(query["per_page"]), int(query.get("page", 1))
        if kind == "releases" and page * size > 1000:
            return Reply({"message": "Only the first 1000 results are available."}, 422)
        rows = self.commits if kind == "commits" else self.releases
        if "sha" in query:
            rows = rows[[c["sha"] for c in rows].index(query["sha"]):]
        link = []
        if page * size < len(rows):
            following = urlencode(query | {"page": page + 1})
            link.append(f'<{API}/repositories/1/{kind}?{following}>; rel="next"')
        if page > 1:
            link.append(f'<{API}/repositories/1/{kind}?{urlencode(query | {"page": 1})}>; rel="first"')
        reply = Reply(rows[(page - 1) * size:page * size], headers={"Link": ", ".join(link)})
        return self.fault(kind, page, reply) if self.fault else reply

    def post(self, url, headers=None, json=None, timeout=None):
        start = int(json["variables"]["cursor"] or 0)
        self.calls.append((urlsplit(url).netloc, "/graphql", json["variables"]))
        nodes = self.releases[start:start + 100]
        reply = Reply({"data": {"repository": {"releases": {
            "totalCount": len(self.releases), "nodes": nodes,
            "pageInfo": {"hasNextPage": start + 100 < len(self.releases),
                         "endCursor": str(start + len(nodes))}}}}})
        return self.fault("graphql", start // 100 + 1, reply) if self.fault else reply


@pytest.fixture
def github(monkeypatch):
    fake = FakeGitHub(commits=250, releases=250)
    monkeypatch.setattr(github_etl.requests, "get", fake.get)
    monkeypatch.setattr(github_etl.requests, "post", fake.post)
    monkeypatch.setattr(github_etl.time, "sleep", fake.sleeps.append)
    return fake


def collect(strict=True):
    return github_etl.GitHubETL(strict_recovery=strict)._collect_framework_metrics("Next.js", "o/r")


@pytest.mark.parametrize("commits,releases", [
    (0, 0), (99, 100), (5000, 1000), (5001, 1001), (5100, 1100), (5477, 4010)])
def test_counts_every_eligible_record_beyond_the_former_caps(github, commits, releases):
    other = FakeGitHub(commits, releases)
    github.commits, github.releases = other.commits, other.releases
    metrics = collect()
    assert metrics["commits_2025"] == sum(metrics["monthly_commits"].values()) == commits
    assert metrics["active_contributors"] == min(commits, 37)
    assert metrics["releases_count"] == releases - len(range(0, releases, 5))
    assert all(host == "api.github.com" for host, _, _ in github.calls)


def test_search_queries_name_the_record_type_they_count(github):
    """The response check derives the expected type from the query, so the query is pinned here."""
    collect()
    window = f"{github_etl.FECHA_INICIO_STR}..{github_etl.FECHA_FIN_STR}"
    assert [query["q"] for _, path, query in github.calls if path == "/search/issues"] == [
        f"repo:o/r is:pr is:merged merged:{window}", f"repo:o/r is:issue closed:{window}"]


def test_drafts_are_not_counted(github):
    github.releases.append(release("draft", None))
    assert collect()["releases_count"] == 200


def test_records_created_during_the_traversal_do_not_corrupt_the_counts(github):
    def publish(kind, page, reply):
        if page == 1 and len(github.releases) == 250 and kind == "graphql":
            github.releases.insert(0, release("new", github.releases[1]["publishedAt"]))
        if kind == "commits" and page == 2 and len(github.commits) == 250:
            github.commits.insert(0, github.commits[0] | {"sha": "f" * 40})
        return reply
    github.fault = publish
    metrics = collect()
    assert (metrics["commits_2025"], metrics["releases_count"]) == (250, 201)


def releases_of(reply):
    return reply.payload["data"]["repository"]["releases"]


def relink(reply, url):
    reply.headers["Link"] = f'<{url}>; rel="next"'


def untrusted(url):
    return lambda reply: relink(reply, url + "?since=x&per_page=100&page=3")


def repeat_page(reply):
    query = urlencode({"since": github_etl.FECHA_INICIO_ISO, "until": github_etl.FECHA_FIN_ISO,
                       "per_page": 100, "sha": f"{0:040x}", "page": 2})
    relink(reply, f"{API}/repositories/1/commits?{query}")


@pytest.mark.parametrize("kind,break_reply,message", [
    ("commits", lambda r: r.headers.clear(), "pagination is incomplete"),
    ("commits", lambda r: r.payload.pop(), "pagination is incomplete"),
    ("commits", lambda r: r.payload.__setitem__(0, {"sha": f"{0:040x}"}), "duplicated"),
    ("commits", untrusted("https://evil.example/repositories/1/commits"), "not trusted"),
    ("commits", untrusted(f"{API}/repositories/1/issues"), "not trusted"),
    ("commits", repeat_page, "did not advance"),
    ("commits", lambda r: setattr(r, "payload", {"message": "x"}), "Invalid"),
    ("graphql", lambda r: releases_of(r).update(pageInfo={"hasNextPage": False}), "incomplete"),
    ("graphql", lambda r: releases_of(r)["pageInfo"].update(endCursor="100"), "did not advance"),
    ("graphql", lambda r: releases_of(r)["nodes"].__setitem__(0, None), "Invalid"),
    ("graphql", lambda r: setattr(r, "payload", {"errors": [{"message": "no"}]}), "request failed"),
])
def test_inconsistent_pages_fail_instead_of_truncating(github, kind, break_reply, message):
    def fault(seen, page, reply):
        if seen == kind and page == 2:
            break_reply(reply)
        return reply
    github.fault = fault
    with pytest.raises(ETLExtractionError, match=message):
        collect()
    assert not any(host == "evil.example" for host, _, _ in github.calls)


@pytest.mark.parametrize("status,headers,waits", [
    (502, {}, [2]),
    (429, {"Retry-After": "7"}, [7]),
    (403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1030"}, [35]),
    (403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "9000"}, None),
    (403, {"X-RateLimit-Remaining": "900", "X-RateLimit-Reset": "1030"}, None),
])
@pytest.mark.parametrize("kind", ["commits", "graphql"])
def test_retries_are_bounded_and_respect_limit_headers(github, monkeypatch, kind, status, headers, waits):
    monkeypatch.setattr(github_etl.time, "time", lambda: 1000)
    failures = []
    def fault(seen, page, reply):
        if seen == kind and page == 2 and not failures:
            failures.append(1)
            return Reply({"message": "x"}, status, headers)
        return reply
    github.fault = fault
    if waits is None:
        with pytest.raises(ETLExtractionError, match="request failed"):
            collect()
    else:
        assert collect()["commits_2025"] == 250
        assert [s for s in github.sleeps if s > 1] == waits


def test_persistent_network_errors_stop_after_the_retry_budget(github, monkeypatch):
    attempts = []
    def fail(*args, **kwargs):
        attempts.append(1)
        raise requests.exceptions.ConnectionError("synthetic")
    monkeypatch.setattr(github_etl.requests, "get", fail)
    with pytest.raises(ETLExtractionError, match="commits request failed"):
        collect()
    assert len(attempts) == github_etl.HTTP_MAX_RETRIES


def test_failure_after_the_first_page_writes_no_dataset(github, monkeypatch):
    github.fault = lambda kind, page, reply: Reply({}, 500) if page == 2 else reply
    etl = github_etl.GitHubETL(strict_recovery=True)
    written = []
    monkeypatch.setattr(etl, "guardar_csv", lambda *args: written.append(args))
    with pytest.raises(ETLExtractionError):
        etl.analizar_commits_frameworks()
    assert not written


def test_legacy_reports_the_rest_release_cap_instead_of_hiding_it(github, caplog):
    github.releases = FakeGitHub(releases=1500).releases
    assert collect(strict=False)["releases_count"] == 800
    assert "releases incompleto" in caplog.text.lower()


class Truncated(Reply):
    def json(self):
        raise ValueError("truncated body")


def test_truncated_body_is_retried_within_the_budget(github):
    broken = []
    def fault(kind, page, reply):
        if page == 2 and kind not in broken:
            broken.append(kind)
            return Truncated(None)
        return reply
    github.fault = fault
    metrics = collect()
    assert (metrics["commits_2025"], metrics["releases_count"]) == (250, 200)


@pytest.mark.parametrize("record", [None, {"commit": {}}])
def test_unreadable_head_commit_fails_with_an_extraction_error(github, record):
    github.fault = lambda kind, page, reply: Reply([record]) if kind == "commits" else reply
    with pytest.raises(ETLExtractionError, match="identity"):
        collect()


GRAPHQL_ERROR = {"errors": [{"message": "Something went wrong"}]}


@pytest.mark.parametrize("payload,headers,waits", [
    (GRAPHQL_ERROR, {}, [2]),
    (GRAPHQL_ERROR, {"Retry-After": "7"}, [7]),
    (GRAPHQL_ERROR, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1030"}, [35]),
    ({"errors": [{"message": "You have exceeded a secondary rate limit"}]}, {}, [60]),
])
def test_graphql_errors_in_a_200_reply_are_retried(github, monkeypatch, payload, headers, waits):
    monkeypatch.setattr(github_etl.time, "time", lambda: 1000)
    failures = []
    def fault(seen, page, reply):
        if seen == "graphql" and page == 2 and not failures:
            failures.append(1)
            return Reply(payload, 200, headers)
        return reply
    github.fault = fault
    assert collect()["releases_count"] == 200
    assert [s for s in github.sleeps if s not in (0.3, 0.5)] == waits


def test_secondary_limit_named_only_in_the_message_backs_off(github):
    failures = []
    def fault(seen, page, reply):
        if seen == "commits" and page == 2 and len(failures) < 2:
            failures.append(1)
            return Reply({"message": "You have exceeded a secondary rate limit"}, 403)
        return reply
    github.fault = fault
    assert collect()["commits_2025"] == 250
    assert [s for s in github.sleeps if s not in (0.3, 0.5)] == [60, 120]
