"""Recovery bridges consume trusted source dates without filesystem timestamps."""

import pytest
from export_history_json import (
    _resolve_dataset_snapshot_sources,
    build_github_languages_public,
    build_so_volume_history,
)


def test_languages_bridge_uses_explicit_source_time(tmp_path):
    latest = tmp_path / "datos/latest"
    latest.mkdir(parents=True)
    (latest / "github_lenguajes.csv").write_text("lenguaje,repos_count,porcentaje\nPython,10,50\n", encoding="utf-8")
    payload = build_github_languages_public(tmp_path, recovery_source_updated_at_utc="2020-01-02T03:04:05Z")
    assert payload["source_updated_at_utc"] == "2020-01-02T03:04:05Z"
    assert payload["languages"][0]["repos_count"] == 10


def test_volume_bridge_without_history_uses_explicit_source_date(tmp_path):
    latest = tmp_path / "datos/latest"
    latest.mkdir(parents=True)
    (latest / "so_volumen_preguntas.csv").write_text("lenguaje,preguntas_nuevas_2025\nPython,12\n", encoding="utf-8")
    index = {"datasets": [], "recovery_timestamps": {"so_volumen_preguntas": "2020-01-02T03:04:05Z"}}
    payload = build_so_volume_history(tmp_path, index)
    assert payload["source_mode"] == "latest"
    assert payload["latest_snapshot_date"] == "2020-01-02"
    assert payload["has_historical_comparison"] is False
    assert payload["latest_items"][0]["preguntas"] == 12


@pytest.mark.parametrize("value", ["2020-01-02", "2020-01-02X00:00:00Z", None])
def test_invalid_recovery_timestamp_rejected(tmp_path, value):
    latest = tmp_path / "datos/latest"
    latest.mkdir(parents=True)
    (latest / "so_volumen_preguntas.csv").write_text("lenguaje,preguntas_nuevas_2025\nPython,12\n", encoding="utf-8")
    index = {"datasets": [], "recovery_timestamps": {"so_volumen_preguntas": value}}
    with pytest.raises(ValueError, match="UTC|timestamp|Timestamp"):
        _resolve_dataset_snapshot_sources(tmp_path, index, "so_volumen_preguntas")


def test_ambiguous_recovery_names_rejected(tmp_path):
    index = {"datasets": [], "recovery_timestamps": {
        "so_volumen": "2020-01-02T03:04:05Z",
        "so_volumen_preguntas": "2020-01-02T03:04:05Z",
    }}
    with pytest.raises(ValueError, match="ambiguous"):
        _resolve_dataset_snapshot_sources(tmp_path, index, ["so_volumen", "so_volumen_preguntas"])
