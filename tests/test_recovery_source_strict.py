"""Strict recovery rejects partial source responses without network access."""

from unittest.mock import MagicMock

import github_etl
import pandas as pd
import pytest
import requests
import stackoverflow_etl
from base_etl import strict_recovery_requested
from exceptions import ETLExtractionError
from github_etl import GitHubETL


def no_network(*args, **kwargs):
    pytest.fail("unexpected network call")


def response(status, payload=None, headers=None):
    result = MagicMock(status_code=status)
    result.json.return_value = payload
    result.headers = headers or {}
    return result


@pytest.fixture
def extractor(monkeypatch):
    monkeypatch.setattr(github_etl, "HTTP_MAX_RETRIES", 1)
    monkeypatch.setattr(github_etl.time, "sleep", lambda _delay: None)
    monkeypatch.setattr(github_etl.requests, "get", no_network)
    monkeypatch.setattr(github_etl.requests, "post", no_network)
    return GitHubETL(strict_recovery=True)


@pytest.mark.parametrize("payload", [{}, {"total_count": 0},
                                     {"total_count": 0, "incomplete_results": True},
                                     {"total_count": True, "incomplete_results": False}])
def test_search_rejects_incomplete_response(extractor, monkeypatch, payload):
    monkeypatch.setattr(github_etl.requests, "get", lambda *a, **kw: response(200, payload))
    with pytest.raises(ETLExtractionError, match="incomplete"):
        extractor._count_search_items("synthetic query")


def test_search_preserves_a_real_zero(extractor, monkeypatch):
    monkeypatch.setattr(github_etl.requests, "get", lambda *a, **kw: response(
        200, {"total_count": 0, "incomplete_results": False, "items": []}))
    assert extractor._count_search_items("synthetic query") == 0


WINDOW = "2025-12-26..2026-12-26"
ISSUES = f"repo:o/r is:issue closed:{WINDOW}"
PULLS = f"repo:o/r is:pr closed:{WINDOW}"
MERGED = f"repo:o/r is:pr is:merged merged:{WINDOW}"
CLOSED = "2026-06-01T12:00:00Z"
ISSUE = {"repository_url": "https://api.github.com/repos/o/r", "state": "closed", "closed_at": CLOSED}
PULL = ISSUE | {"pull_request": {"merged_at": CLOSED}}
UNMERGED = ISSUE | {"pull_request": {"merged_at": None}}


def searching(monkeypatch, total, items, sent=None):
    def get(url, headers=None, params=None, timeout=None):
        if sent is not None:
            sent.append(params)
        payload = {"total_count": total, "incomplete_results": False}
        return response(200, payload if items is None else payload | {"items": items})
    monkeypatch.setattr(github_etl.requests, "get", get)


@pytest.mark.parametrize("query,item", [
    (ISSUES, ISSUE), (PULLS, PULL), (PULLS, UNMERGED), (MERGED, PULL),
    (ISSUES, ISSUE | {"closed_at": "2025-12-26T00:00:00Z"}),
    (ISSUES, ISSUE | {"closed_at": "2026-12-26T23:59:59Z"}),
    (ISSUES, ISSUE | {"repository_url": "https://api.github.com/repos/O/R"}),
])
def test_search_accepts_results_that_match_the_query(extractor, monkeypatch, query, item):
    searching(monkeypatch, 7, [item, item])
    assert extractor._count_search_items(query) == 7


@pytest.mark.parametrize("query,item", [
    # A token without issues: read gets pull requests back for is:issue.
    (ISSUES, PULL), (PULLS, ISSUE), (MERGED, ISSUE), (MERGED, UNMERGED),
    (ISSUES, ISSUE | {"repository_url": "https://api.github.com/repos/o/other"}),
    (ISSUES, ISSUE | {"repository_url": "https://api.github.com/repos/xo/r"}),
    (ISSUES, ISSUE | {"state": "open"}),
    (ISSUES, ISSUE | {"closed_at": "2025-12-25T23:59:59Z"}),
    (ISSUES, ISSUE | {"closed_at": None}),
    (MERGED, PULL | {"pull_request": {"merged_at": "2027-01-01T00:00:00Z"}}),
    (ISSUES, None),
])
def test_search_rejects_results_that_do_not_match_the_query(extractor, monkeypatch, query, item):
    valid = PULL if "is:pr" in query else ISSUE
    searching(monkeypatch, 7, [valid, item])
    with pytest.raises(ETLExtractionError, match="outside the query"):
        extractor._count_search_items(query)


@pytest.mark.parametrize("total,items", [(7, []), (7, None), (0, None), (0, [ISSUE]), (1, [ISSUE, ISSUE]),
                                         (7, {"first": ISSUE})])
def test_search_rejects_totals_that_contradict_the_results(extractor, monkeypatch, total, items):
    searching(monkeypatch, total, items)
    with pytest.raises(ETLExtractionError, match="contradicts"):
        extractor._count_search_items(ISSUES)


@pytest.mark.parametrize("strict,sample", [(True, 100), (False, 1)])
def test_only_strict_search_fetches_and_checks_a_sample(extractor, monkeypatch, strict, sample):
    extractor.strict_recovery, sent = strict, []
    searching(monkeypatch, 3, [ISSUE], sent)
    assert extractor._count_search_items(ISSUES) == 3
    assert sent == [{"q": ISSUES, "per_page": sample}]
    searching(monkeypatch, 3, [PULL], sent)
    if strict:
        with pytest.raises(ETLExtractionError):
            extractor._count_search_items(ISSUES)
    else:
        assert extractor._count_search_items(ISSUES) == 3


@pytest.mark.parametrize("method", ["_count_search_items", "_count_releases_since",
                                   "_collect_framework_metrics"])
def test_request_failure_does_not_become_zero_or_partial(extractor, monkeypatch, method):
    def fail(*args, **kwargs):
        raise requests.exceptions.ConnectionError("synthetic failure")
    monkeypatch.setattr(github_etl.requests, "get", fail)
    monkeypatch.setattr(github_etl.requests, "post", fail)
    args = ("framework", "owner/repo") if method == "_collect_framework_metrics" else ("owner/repo",)
    with pytest.raises(ETLExtractionError):
        getattr(extractor, method)(*args)


@pytest.mark.parametrize("payload", [{"items": []}, {"items": [], "total_count": 0,
                                                        "incomplete_results": True}])
def test_repository_search_requires_complete_response(extractor, monkeypatch, payload):
    monkeypatch.setattr(extractor, "_build_repo_search_queries", lambda _: [
        {"pages": 1, "label": "synthetic", "q": "synthetic"}])
    monkeypatch.setattr(github_etl.requests, "get", lambda *a, **kw: response(200, payload))
    with pytest.raises(ETLExtractionError, match="incomplete"):
        extractor.extraer_repos(max_repos=1)


def test_contributors_failure_does_not_create_zero_row(extractor, monkeypatch):
    extractor.df_repos = pd.DataFrame([{"repo_name": "owner/repo", "stars": 1, "language": "Python"}])
    monkeypatch.setattr(github_etl.requests, "get", lambda *a, **kw: response(500))
    written = []
    monkeypatch.setattr(extractor, "guardar_csv", lambda *a: written.append(a))
    with pytest.raises(ETLExtractionError, match="contributors request failed"):
        extractor.analizar_correlacion()
    assert not written


@pytest.mark.parametrize("value,expected", [(None, False), ("0", False), ("1", True)])
def test_strict_recovery_selection_is_explicit(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("TTAP_RECOVERY_STRICT", raising=False)
    else:
        monkeypatch.setenv("TTAP_RECOVERY_STRICT", value)
    assert strict_recovery_requested() is expected


def test_invalid_strict_selection_does_not_fall_back(monkeypatch):
    monkeypatch.setenv("TTAP_RECOVERY_STRICT", "true")
    with pytest.raises(ValueError, match="must be 0 or 1"):
        strict_recovery_requested()


@pytest.mark.parametrize("name", ["ETL_REFERENCE_DATE_UTC", "ETL_REFERENCE_DATE"])
def test_strict_source_rejects_external_reference_date(monkeypatch, name):
    monkeypatch.setenv("TTAP_RECOVERY_STRICT", "1")
    monkeypatch.setenv(name, "2026-12-14")
    with pytest.raises(ValueError, match="cannot override"):
        strict_recovery_requested()


def test_legacy_source_keeps_existing_reference_date_behavior(monkeypatch):
    monkeypatch.setenv("TTAP_RECOVERY_STRICT", "0")
    monkeypatch.setenv("ETL_REFERENCE_DATE_UTC", "2026-12-14")
    assert strict_recovery_requested() is False


@pytest.mark.parametrize("module,class_name", [(github_etl, "GitHubETL"),
                                               (stackoverflow_etl, "StackOverflowETL")])
@pytest.mark.parametrize("value,expected", [("0", False), ("1", True)])
def test_cli_entrypoint_passes_explicit_mode(monkeypatch, module, class_name, value, expected):
    monkeypatch.setenv("TTAP_RECOVERY_STRICT", value)
    factory = MagicMock()
    monkeypatch.setattr(module, class_name, factory)
    module.main()
    factory.assert_called_once_with(strict_recovery=expected)
    factory.return_value.ejecutar.assert_called_once_with()


@pytest.mark.parametrize("items,total", [([], 20), ([{"full_name": "x"}], 20)])
def test_search_rejects_contradictory_page(extractor, monkeypatch, items, total):
    monkeypatch.setattr(extractor, "_build_repo_search_queries", lambda _: [
        {"pages": 1, "label": "synthetic", "q": "synthetic"}])
    payload = {"items": items, "total_count": total, "incomplete_results": False}
    monkeypatch.setattr(github_etl.requests, "get", lambda *a, **kw: response(200, payload))
    with pytest.raises(ETLExtractionError, match="page is incomplete"):
        extractor.extraer_repos(max_repos=1)


def test_duplicate_commit_across_pages_is_not_counted(extractor, monkeypatch):
    day = {"date": github_etl.FECHA_FIN_STR + "T00:00:00Z"}
    commit = {"sha": "a" * 40, "commit": {"author": day, "committer": day}}
    following = ("https://api.github.com/repos/owner/repo/commits"
                 f"?since={github_etl.FECHA_INICIO_ISO}&until={github_etl.FECHA_FIN_ISO}"
                 f"&per_page=100&sha={'a' * 40}&page=2")
    link = {"Link": f'<{following}>; rel="next"'}
    page = [commit] + [{**commit, "sha": f"{n:040x}"} for n in range(99)]
    previous = {"Link": f'<{following[:-1]}1>; rel="prev"'}
    pages = iter([response(200, [commit]), response(200, page, link), response(200, [commit], previous)])
    monkeypatch.setattr(github_etl.requests, "get", lambda *a, **kw: next(pages))
    with pytest.raises(ETLExtractionError, match="duplicated"):
        extractor._collect_framework_metrics("synthetic", "owner/repo")


@pytest.mark.parametrize("nodes", [[], [{"id": "R1", "publishedAt": None}]])
def test_short_releases_page_cannot_claim_another_page(extractor, monkeypatch, nodes):
    connection = {"totalCount": 5, "nodes": nodes, "pageInfo": {"hasNextPage": True, "endCursor": None}}
    payload = {"data": {"repository": {"releases": connection}}}
    monkeypatch.setattr(github_etl.requests, "post", lambda *a, **kw: response(200, payload))
    with pytest.raises(ETLExtractionError, match="pagination is incomplete"):
        extractor._count_releases_since("owner/repo")


def test_empty_commits_page_cannot_claim_another_page(extractor, monkeypatch):
    headers = {"Link": '<https://api.github.com/repos/owner/repo/commits?page=2>; rel="next"'}
    monkeypatch.setattr(github_etl.requests, "get", lambda *a, **kw: response(200, [], headers))
    with pytest.raises(ETLExtractionError, match="pagination is incomplete"):
        extractor._collect_framework_metrics("synthetic", "owner/repo")


def test_commits_limit_rejects_a_remaining_next_page(extractor, monkeypatch):
    monkeypatch.setattr(github_etl, "MAX_COLLECTION_PAGES", 3)
    pages = []

    def next_page(url, **kwargs):
        pages.append(url)
        size = (kwargs["params"] or {}).get("per_page", 100)
        query = (f"since={github_etl.FECHA_INICIO_ISO}&until={github_etl.FECHA_FIN_ISO}"
                 f"&per_page={size}&page={len(pages) + 1}")
        if size == 100:
            query += f"&sha={0:040x}"
        commits = [{"sha": f"{len(pages) * 100 + i:040x}" if len(pages) > 1 else f"{0:040x}",
                    "commit": {role: {"date": github_etl.FECHA_FIN_STR + "T00:00:00Z"}
                               for role in ("author", "committer")}} for i in range(size)]
        link = f'<https://api.github.com/repos/owner/repo/commits?{query}>; rel="next"'
        return response(200, commits, {"Link": link})

    monkeypatch.setattr(github_etl.requests, "get", next_page)
    with pytest.raises(ETLExtractionError, match="pagination limit reached"):
        extractor._collect_framework_metrics("synthetic", "owner/repo")
