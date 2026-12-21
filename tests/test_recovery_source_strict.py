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


def response(status, payload=None, headers=None):
    result = MagicMock(status_code=status)
    result.json.return_value = payload
    result.headers = headers or {}
    return result


@pytest.fixture
def extractor(monkeypatch):
    monkeypatch.setattr(github_etl, "HTTP_MAX_RETRIES", 1)
    monkeypatch.setattr(github_etl.time, "sleep", lambda _delay: None)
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
        200, {"total_count": 0, "incomplete_results": False}))
    assert extractor._count_search_items("synthetic query") == 0


@pytest.mark.parametrize("method", ["_count_search_items", "_count_releases_since",
                                   "_collect_framework_metrics"])
def test_request_failure_does_not_become_zero_or_partial(extractor, monkeypatch, method):
    def fail(*args, **kwargs):
        raise requests.exceptions.ConnectionError("synthetic failure")
    monkeypatch.setattr(github_etl.requests, "get", fail)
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
    commit = {"sha": "a" * 40, "commit": {"author": {"date": "2026-01-01T00:00:00Z"}}}
    pages = iter([response(200, [commit]), response(200, [commit])])
    monkeypatch.setattr(github_etl.requests, "get", lambda *a, **kw: next(pages))
    with pytest.raises(ETLExtractionError, match="duplicated"):
        extractor._collect_framework_metrics("synthetic", "owner/repo")


@pytest.mark.parametrize("items", [[], [{}]])
def test_short_releases_page_cannot_claim_another_page(extractor, monkeypatch, items):
    headers = {"Link": '<https://api.github.com/repos/owner/repo/releases?page=2>; rel="next"'}
    monkeypatch.setattr(github_etl.requests, "get", lambda *a, **kw: response(200, items, headers))
    with pytest.raises(ETLExtractionError, match="pagination is incomplete"):
        extractor._count_releases_since("owner/repo")


def test_empty_commits_page_cannot_claim_another_page(extractor, monkeypatch):
    headers = {"Link": '<https://api.github.com/repos/owner/repo/commits?page=2>; rel="next"'}
    monkeypatch.setattr(github_etl.requests, "get", lambda *a, **kw: response(200, [], headers))
    with pytest.raises(ETLExtractionError, match="pagination is incomplete"):
        extractor._collect_framework_metrics("synthetic", "owner/repo")


def test_commits_limit_rejects_a_remaining_next_page(extractor, monkeypatch):
    def next_page(*args, **kwargs):
        page = kwargs["params"]["page"]
        commit = {"sha": f"{page:040x}", "commit": {"author": {"date": "2026-01-01T00:00:00Z"}}}
        return response(200, [commit], {"Link": '<https://api.github.com/next>; rel="next"'})
    monkeypatch.setattr(github_etl.requests, "get", next_page)
    with pytest.raises(ETLExtractionError, match="pagination limit reached"):
        extractor._collect_framework_metrics("synthetic", "owner/repo")
