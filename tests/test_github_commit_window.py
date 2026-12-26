"""Commit totals and the monthly series share one window and one date: the committer's."""

import json
import os
import subprocess
import sys
from pathlib import Path

import github_etl
import pytest
from exceptions import ETLExtractionError

SINCE, UNTIL = "2025-12-26T00:00:00Z", "2026-12-26T23:59:59Z"


class Reply:
    status_code, headers = 200, {}

    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


def commit(number, committed, authored=None):
    """One REST record; a date given as None is absent from the payload."""
    detail = {role: {"date": value} for role, value in
              (("committer", committed), ("author", authored or committed)) if value is not None}
    return {"sha": f"{number:040x}", "author": {"login": f"user{number}"}, "commit": detail}


def set_window(monkeypatch, since=SINCE, until=UNTIL):
    for name, value in (("FECHA_INICIO_STR", since[:10]), ("FECHA_INICIO_ISO", since),
                        ("FECHA_FIN_STR", until[:10]), ("FECHA_FIN_ISO", until)):
        monkeypatch.setattr(github_etl, name, value, raising=False)


@pytest.fixture
def collect(monkeypatch):
    """Run the extractor over fixed records, returned as sent, whatever the query asked for."""
    set_window(monkeypatch)
    queries = []

    def run(*commits, strict=True):
        def get(url, headers=None, params=None, timeout=None):
            if url.endswith("/search/issues"):
                return Reply({"total_count": 0, "incomplete_results": False, "items": []})
            if url.endswith("/releases"):
                return Reply([])
            queries.append(dict(params or {}))
            return Reply(list(commits[:params["per_page"]]))

        def post(url, **kwargs):
            empty = {"totalCount": 0, "nodes": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}
            return Reply({"data": {"repository": {"releases": empty}}})

        monkeypatch.setattr(github_etl.requests, "get", get)
        monkeypatch.setattr(github_etl.requests, "post", post)
        return github_etl.GitHubETL(strict_recovery=strict)._collect_framework_metrics("Angular", "o/r")

    run.queries = queries
    return run


def series(metrics):
    rows = github_etl.GitHubETL()._build_monthly_framework_rows("Angular", "o/r", metrics["monthly_commits"])
    return {row["month"]: row["commits"] for row in rows}


def test_months_follow_the_committer_date_that_selected_the_commit(collect):
    metrics = collect(
        commit(1, "2026-02-26T21:47:02Z", authored="2024-10-15T18:02:08Z"),  # authored before the window
        commit(2, "2026-01-02T07:00:00Z", authored="2025-12-31T23:00:00Z"),  # crosses a year
        commit(3, "2026-12-01T00:10:00Z", authored="2026-11-30T23:00:00Z"))  # crosses a month
    assert metrics["monthly_commits"] == {"2026-02": 1, "2026-01": 1, "2026-12": 1}
    assert metrics["commits_2025"] == sum(series(metrics).values()) == 3


def test_commit_listing_is_bounded_by_both_whole_utc_days(collect):
    collect(commit(1, "2026-05-01T00:00:00Z"))
    listing = collect.queries[-1]
    assert (listing["since"], listing["until"]) == (SINCE, UNTIL)


def test_both_limits_are_inclusive_and_edge_months_are_partial(collect):
    metrics = collect(commit(1, SINCE), commit(2, UNTIL))
    months = series(metrics)
    assert len(months) == 13
    assert (list(months)[0], list(months)[-1]) == ("2025-12", "2026-12")
    assert (months["2025-12"], months["2026-12"], months["2026-06"]) == (1, 1, 0)
    assert metrics["commits_2025"] == sum(months.values()) == 2


@pytest.mark.parametrize("outside", [
    "2025-12-25T23:59:59Z", "2026-12-27T00:00:00Z", "2026-12-26T20:00:00-05:00"])
def test_commit_outside_the_window_is_rejected_or_left_out(collect, outside):
    records = (commit(1, "2026-05-01T00:00:00Z"), commit(2, outside))
    with pytest.raises(ETLExtractionError, match="outside the observation window"):
        collect(*records)
    metrics = collect(*records, strict=False)
    assert (metrics["commits_2025"], metrics["active_contributors"]) == (1, 1)
    assert metrics["monthly_commits"] == {"2026-05": 1}


def test_committer_offset_is_normalised_to_utc_before_bucketing(collect):
    metrics = collect(commit(1, "2026-02-01T00:30:00+02:00"), commit(2, "2026-02-28T23:30:00-02:00"))
    assert metrics["monthly_commits"] == {"2026-01": 1, "2026-03": 1}


@pytest.mark.parametrize("committed", [
    None, "", "not-a-date", "2026-05-01", "2026-05-01T10:00:00", "2026-02-29T00:00:00Z"])
def test_strict_recovery_requires_a_readable_committer_timestamp(collect, committed):
    with pytest.raises(ETLExtractionError, match="valid committer date"):
        collect(commit(1, committed, authored="2026-05-01T00:00:00Z"))


def test_legacy_run_still_dates_a_commit_without_committer_by_its_author(collect):
    metrics = collect(commit(1, None, authored="2026-05-01T00:00:00Z"), strict=False)
    assert (metrics["commits_2025"], metrics["monthly_commits"]) == (1, {"2026-05": 1})


def test_leap_day_and_quiet_months_stay_in_the_series(collect, monkeypatch):
    set_window(monkeypatch, "2027-03-01T00:00:00Z", "2028-02-29T23:59:59Z")
    months = series(collect(commit(1, "2028-02-29T23:59:59Z")))
    assert len(months) == 12
    assert months["2028-02"] == sum(months.values()) == 1


@pytest.mark.parametrize("reference,since,until", [
    ("2026-12-26", "2025-12-26T00:00:00Z", "2026-12-26T23:59:59Z"),
    ("2026-12-26T02:23:00Z", "2025-12-26T00:00:00Z", "2026-12-26T23:59:59Z"),
    ("2026-12-26T20:00:00-05:00", "2025-12-27T00:00:00Z", "2026-12-27T23:59:59Z"),
    ("2028-02-29", "2027-03-01T00:00:00Z", "2028-02-29T23:59:59Z"),
])
def test_reference_date_defines_whole_utc_days(reference, since, until):
    backend = Path(__file__).resolve().parents[1] / "backend"
    code = ("import json; from config import settings as s; "
            "print(json.dumps([s.FECHA_INICIO_ISO, s.FECHA_FIN_ISO, s.FECHA_INICIO_STR, s.FECHA_FIN_STR]))")
    output = subprocess.run([sys.executable, "-c", code], cwd=backend, check=True, capture_output=True,
                            env=os.environ | {"ETL_REFERENCE_DATE_UTC": reference}).stdout
    assert json.loads(output.splitlines()[-1]) == [since, until, since[:10], until[:10]]
