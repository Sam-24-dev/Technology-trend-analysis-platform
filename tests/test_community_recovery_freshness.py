"""Pure recovery freshness checks; no files or external services."""

from datetime import datetime, timedelta, timezone

import pytest

from quality.source_freshness import (
    REQUIRED_SOURCE_DATASETS, check_recovery_core_freshness, parse_recovery_utc,
    recovery_execution_time,
)


NOW = datetime(2026, 12, 14, tzinfo=timezone.utc)


def test_freshness_cli_reexports_the_shared_recovery_rules():
    from scripts import check_source_freshness as cli
    assert cli.REQUIRED_SOURCE_DATASETS is REQUIRED_SOURCE_DATASETS
    assert cli.parse_recovery_utc is parse_recovery_utc
    assert cli.recovery_execution_time is recovery_execution_time
    assert cli.check_recovery_core_freshness is check_recovery_core_freshness


def stamp(value):
    return value.isoformat().replace("+00:00", "Z")


def summaries(at):
    return [
        {"dataset": dataset, "updated_at_utc": stamp(at)}
        for source in ("github", "stackoverflow")
        for dataset in REQUIRED_SOURCE_DATASETS[source]
    ]


def test_exact_192_hours_is_accepted_for_both_sources():
    at = NOW - timedelta(hours=192)
    assert check_recovery_core_freshness(summaries(at), clock=lambda: NOW) == {
        "github": stamp(at), "stackoverflow": stamp(at),
    }


@pytest.mark.parametrize("source", ["github", "stackoverflow"])
@pytest.mark.parametrize("defect", ["missing", "duplicate", "future", "invalid", "stale"])
def test_missing_or_invalid_required_source_fails_closed(source, defect):
    items = summaries(NOW)
    dataset = REQUIRED_SOURCE_DATASETS[source][0]
    item = next(value for value in items if value["dataset"] == dataset)
    if defect == "missing":
        items.remove(item)
    elif defect == "duplicate":
        items.append(dict(item))
    elif defect == "future":
        item["updated_at_utc"] = stamp(NOW + timedelta(seconds=1))
    elif defect == "invalid":
        item["updated_at_utc"] = "invalid"
    else:
        item["updated_at_utc"] = stamp(NOW - timedelta(hours=192, seconds=1))
    with pytest.raises(ValueError, match=source):
        check_recovery_core_freshness(items, clock=lambda: NOW)


@pytest.mark.parametrize("reference", ["invalid", "2026-12-14T00:00:00+00:00", "", "2026-12-14Z", "2026-12-14X00:00:00Z"])
def test_invalid_reference_does_not_fall_back_to_filesystem(reference):
    with pytest.raises(ValueError):
        parse_recovery_utc(reference)


@pytest.mark.parametrize("limit", [193, -1, True, 192.5])
def test_cannot_relax_limit(limit):
    with pytest.raises(ValueError, match="age limit"):
        check_recovery_core_freshness(summaries(NOW), clock=lambda: NOW, max_source_age_hours=limit)


@pytest.mark.parametrize("value", ["2026-12-14Z", "2026-12-14X00:00:00Z"])
def test_noncanonical_dataset_timestamp_is_rejected(value):
    items = summaries(NOW)
    items[0]["updated_at_utc"] = value
    with pytest.raises(ValueError):
        check_recovery_core_freshness(items, clock=lambda: NOW)


@pytest.mark.parametrize("zone", ["UTC", "America/Guayaquil", "Pacific/Auckland"])
def test_canonical_parser_is_utc_not_local(monkeypatch, zone):
    monkeypatch.setenv("TZ", zone)
    assert parse_recovery_utc("2026-12-14T00:00:00.123456Z") == NOW + timedelta(microseconds=123456)
    assert parse_recovery_utc("2026-12-14T00:00:00Z").tzinfo == timezone.utc
    for invalid in ("2026-12-14Z", "2026-12-14X00:00:00Z", "2026-12-14T00:00:00+05:00", "2026-02-30T00:00:00Z"):
        with pytest.raises(ValueError):
            parse_recovery_utc(invalid)


@pytest.mark.parametrize("at", [NOW.replace(tzinfo=None), NOW.astimezone(timezone(timedelta(hours=-5))), "2026-12-14T00:00:00Z"])
def test_clock_must_return_an_aware_utc_instant(at):
    with pytest.raises(ValueError, match="clock"):
        recovery_execution_time(lambda: at)


def test_default_clock_explicitly_requests_utc(monkeypatch):
    import quality.source_freshness as freshness

    class ExecutionClock(datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz is timezone.utc
            return cls(2026, 12, 14, tzinfo=timezone.utc)

    monkeypatch.setattr(freshness, "datetime", ExecutionClock)
    assert freshness.recovery_execution_time() == NOW


def test_october_data_cannot_use_an_old_manifest_as_clock():
    with pytest.raises(ValueError, match="stale"):
        check_recovery_core_freshness(summaries(datetime(2026, 10, 26, tzinfo=timezone.utc)), clock=lambda: NOW)


def test_raw_manifest_reference_is_not_an_operational_clock_argument():
    with pytest.raises(TypeError):
        check_recovery_core_freshness(summaries(NOW), reference_time_utc="2026-10-26T00:00:00Z")


@pytest.mark.parametrize("age,valid", [(timedelta(hours=192), True), (timedelta(hours=192, microseconds=1), False)])
def test_subsecond_boundary(age, valid):
    values = summaries(NOW - age)
    if valid:
        assert check_recovery_core_freshness(values, clock=lambda: NOW)
    else:
        with pytest.raises(ValueError, match="stale"):
            check_recovery_core_freshness(values, clock=lambda: NOW)
