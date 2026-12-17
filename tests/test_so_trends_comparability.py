import pytest
from backend.export_history_json import (
    _build_so_trends_history_payload_from_series,
    _compute_so_trends_series,
)


@pytest.mark.parametrize(
    ("points", "comparison", "relative", "retention"),
    [([], False, False, None), ([12], False, False, None),
     ([0], False, False, None), ([0, 12], True, False, None),
     ([12, 0], True, True, 0), ([12, 12], True, True, 100),
     ([12, 24], True, True, 200), ([24, 12], True, True, 50)],
)
def test_comparison_availability(points, comparison, relative, retention):
    months = [f"2026-{index + 1:02d}" for index in range(len(points))]
    series = _compute_so_trends_series(months, "Example", points)
    payload = _build_so_trends_history_payload_from_series(months, [series])
    assert series["has_comparison"] is comparison
    assert series["has_relative_comparison"] is relative
    best = payload["summary"]["best_retention"]
    assert (best["retention_pct"] if best else None) == retention
    assert payload["series"] == [series]
    assert (payload["summary"]["current_leader"] is not None) is bool(points)


def test_invalid_series_cannot_displace_valid_ranked_series():
    months = ["2026-01", "2026-02"]
    valid = _compute_so_trends_series(months, "Valid", [12, 12])
    invalid = _compute_so_trends_series(months, "Invalid", [0, 999])
    invalid["has_relative_comparison"] = True
    payload = _build_so_trends_history_payload_from_series(months, [valid, invalid])
    assert payload["summary"]["best_retention"]["tecnologia"] == "Valid"
    assert invalid["has_relative_comparison"] is False
    assert payload["summary"]["largest_relative_drop"] is None
    assert payload["summary"]["largest_absolute_drop"] is None
