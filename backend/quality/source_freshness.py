"""Shared source freshness rules for backend consumers and the CLI guard."""

from __future__ import annotations

import re
from datetime import datetime, timezone


DEFAULT_MAX_SOURCE_AGE_HOURS = 192

REQUIRED_SOURCE_DATASETS = {
    "github": (
        "github_ai_repos_insights",
        "github_commits_frameworks",
        "github_commits_frameworks_monthly",
        "github_correlacion",
        "github_lenguajes",
        "github_repos_2025",
    ),
    "stackoverflow": (
        "so_volumen_preguntas",
        "so_tasa_aceptacion",
        "so_tendencias_mensuales",
    ),
    "reddit": (
        "reddit_sentimiento_frameworks",
        "reddit_temas_emergentes",
        "interseccion_github_reddit",
    ),
}

FINAL_REDDIT_BRIDGES = {
    "reddit_sentimiento_frameworks": ("reddit_sentimiento_public.json", "source_updated_at_utc"),
    "reddit_temas_emergentes": ("reddit_temas_history.json", "generated_at_utc"),
    "interseccion_github_reddit": ("reddit_interseccion_history.json", "generated_at_utc"),
}

def _parse_utc_timestamp(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.endswith("Z"):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None

def _oldest_required_timestamp(
    dataset_summaries: object,
    required_datasets: tuple[str, ...],
) -> tuple[str, datetime] | None:
    if not isinstance(dataset_summaries, list):
        return None

    summaries = {
        str(summary.get("dataset")): summary
        for summary in dataset_summaries
        if isinstance(summary, dict)
    }
    timestamps: list[tuple[str, datetime]] = []
    for dataset in required_datasets:
        summary = summaries.get(dataset)
        timestamp = _parse_utc_timestamp(summary.get("updated_at_utc")) if summary else None
        if timestamp is None:
            return None
        timestamps.append((str(summary["updated_at_utc"]), timestamp))

    return min(timestamps, key=lambda item: item[1])

def _source_error(
    dataset_summaries: object,
    source: str,
    required_datasets: tuple[str, ...],
    reference_at: datetime,
) -> str | None:
    if not isinstance(dataset_summaries, list):
        return f"Source freshness unavailable: {source} has no canonical dataset summaries"

    seen_datasets: set[str] = set()
    required_names = set(required_datasets)
    for summary in dataset_summaries:
        if not isinstance(summary, dict):
            continue
        dataset = str(summary.get("dataset"))
        if dataset not in required_names:
            continue
        if dataset in seen_datasets:
            return f"Source freshness invalid: {source} has duplicate required dataset {dataset}"
        seen_datasets.add(dataset)

    summaries = {
        str(summary.get("dataset")): summary
        for summary in dataset_summaries
        if isinstance(summary, dict)
    }
    for dataset in required_datasets:
        summary = summaries.get(dataset)
        if summary is None:
            return f"Source freshness unavailable: {source} is missing required dataset {dataset}"
        timestamp = _parse_utc_timestamp(summary.get("updated_at_utc"))
        if timestamp is None:
            return f"Source freshness unavailable: {source} has invalid updated_at_utc for {dataset}"
        if timestamp > reference_at:
            return f"Source freshness invalid: {source} has future updated_at_utc for {dataset}"
    return None

def parse_recovery_utc(value: object) -> datetime:
    """Parse complete canonical UTC timestamps without host timezone inference."""
    if not isinstance(value, str) or re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", value,
    ) is None:
        raise ValueError("Invalid canonical UTC timestamp")
    parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    if parsed.tzinfo is None or parsed.utcoffset().total_seconds() != 0:
        raise ValueError("Invalid UTC timezone")
    return parsed

def recovery_execution_time(clock=None) -> datetime:
    """Capture the execution clock, never a package or manifest timestamp."""
    value = datetime.now(timezone.utc) if clock is None else clock()
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset().total_seconds() != 0:
        raise ValueError("Recovery clock must return an aware UTC datetime")
    return value

def check_recovery_core_freshness(
    dataset_summaries: object, *, clock=None,
    max_source_age_hours: int = DEFAULT_MAX_SOURCE_AGE_HOURS,
) -> dict[str, str]:
    """Check explicit canonical timestamps for both mandatory recovery sources.

    This does not validate community provenance or authorize publication.
    """
    reference_at = recovery_execution_time(clock)
    if type(max_source_age_hours) is not int or not 0 <= max_source_age_hours <= DEFAULT_MAX_SOURCE_AGE_HOURS:
        raise ValueError("Recovery freshness invalid: age limit")
    result = {}
    for source in ("github", "stackoverflow"):
        required = REQUIRED_SOURCE_DATASETS[source]
        if isinstance(dataset_summaries, list):
            for summary in dataset_summaries:
                if isinstance(summary, dict) and summary.get("dataset") in required:
                    try:
                        parse_recovery_utc(summary.get("updated_at_utc"))
                    except ValueError as exc:
                        raise ValueError(f"Recovery freshness invalid: {source} timestamp") from exc
        error = _source_error(dataset_summaries, source, required, reference_at)
        if error:
            raise ValueError(error)
        oldest = _oldest_required_timestamp(dataset_summaries, required)
        if oldest is None:
            raise ValueError(f"Recovery freshness unavailable: {source}")
        timestamp, at = oldest
        if (reference_at - at).total_seconds() > max_source_age_hours * 3600:
            raise ValueError(f"Recovery freshness stale: {source}")
        result[source] = timestamp
    return result
