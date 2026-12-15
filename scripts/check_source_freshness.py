"""Reject canonical source snapshots that are too old to publish."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# File, module and library entry points share the same backend implementation.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from quality.source_freshness import (  # noqa: E402
    DEFAULT_MAX_SOURCE_AGE_HOURS,
    FINAL_REDDIT_BRIDGES,
    REQUIRED_SOURCE_DATASETS,
    _oldest_required_timestamp,
    _parse_utc_timestamp,
    _source_error,
    check_recovery_core_freshness as check_recovery_core_freshness,
    parse_recovery_utc as parse_recovery_utc,
    recovery_execution_time as recovery_execution_time,
)

def _final_reddit_lineage_error(project_root: Path, dataset_summaries: object, package=None) -> str | None:
    if not isinstance(dataset_summaries, list):
        return None
    assets_root = project_root / "frontend" / "assets" / "data"
    bridge_paths = {dataset: assets_root / filename for dataset, (filename, _) in FINAL_REDDIT_BRIDGES.items()}
    if package is None and not any(path.exists() for path in bridge_paths.values()):
        return None

    summaries = {
        str(summary.get("dataset")): summary
        for summary in dataset_summaries
        if isinstance(summary, dict)
    }
    for dataset, (filename, timestamp_field) in FINAL_REDDIT_BRIDGES.items():
        bridge_path = assets_root / filename
        if not bridge_path.exists():
            return f"Source freshness unavailable: final canonical Reddit bridge missing for {dataset}"
        try:
            bridge = json.loads(bridge_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return f"Source freshness unavailable: final canonical Reddit bridge unreadable for {dataset}"
        provenance = bridge.get("source_provenance") if isinstance(bridge, dict) else None
        marked = isinstance(provenance, dict) and provenance.get("mode") == "source_package"
        if marked != (package is not None):
            return "Source freshness invalid: Reddit source-package bridges require explicit validated package context"
        if marked:
            if (provenance.get("source") != "reddit" or provenance.get("source_date_utc") != package["source_date_utc"]
                    or bridge.get("source_updated_at_utc") != package["extraction_finished_at_utc"]):
                return "Source freshness invalid: Reddit bridge does not match validated package context"
            timestamp_field = "source_updated_at_utc"
        timestamp = _parse_utc_timestamp(bridge.get(timestamp_field)) if isinstance(bridge, dict) else None
        summary = summaries.get(dataset)
        if timestamp is None or summary is None or summary.get("updated_at_utc") != bridge.get(timestamp_field):
            return f"Source freshness invalid: final canonical timestamp mismatch: reddit {dataset}"
    return None








def check_source_freshness(
    project_root: Path | str,
    *,
    max_source_age_hours: int = DEFAULT_MAX_SOURCE_AGE_HOURS,
    reddit_source_package_date_utc: str | None = None,
) -> dict[str, object]:
    """Validate source timestamps against the manifest generation time."""
    package = None
    if reddit_source_package_date_utc is not None:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
        from reddit_source_package import validate_reddit_source_package
        package = validate_reddit_source_package(project_root, reddit_source_package_date_utc)
    manifest_path = Path(project_root) / "frontend" / "assets" / "data" / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("Source freshness unavailable: run manifest must be a JSON object")

    reference_at = _parse_utc_timestamp(manifest.get("generated_at_utc"))
    if reference_at is None:
        raise ValueError("Source freshness unavailable: manifest generated_at_utc is invalid")

    source_updated_at_utc: dict[str, str] = {}
    errors: list[str] = []
    dataset_summaries = manifest.get("dataset_summaries")
    lineage_error = _final_reddit_lineage_error(Path(project_root), dataset_summaries, package)
    if lineage_error is not None:
        errors.append(lineage_error)
    for source, required_datasets in REQUIRED_SOURCE_DATASETS.items():
        source_error = _source_error(dataset_summaries, source, required_datasets, reference_at)
        if source_error is not None:
            errors.append(source_error)
            continue

        oldest = _oldest_required_timestamp(dataset_summaries, required_datasets)
        if oldest is None:
            errors.append(f"Source freshness unavailable: {source} has no valid canonical updated_at_utc")
            continue
        updated_at_raw, updated_at = oldest
        source_updated_at_utc[source] = updated_at_raw
        age_hours = (reference_at - updated_at).total_seconds() / 3600
        if age_hours > max_source_age_hours:
            errors.append(
                f"Source freshness stale: {source} is {age_hours:.1f}h old "
                f"(maximum {max_source_age_hours}h)"
            )

    if errors:
        raise ValueError("; ".join(errors))

    return {
        "max_source_age_hours": max_source_age_hours,
        "source_updated_at_utc": source_updated_at_utc,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path("."))
    parser.add_argument("--max-source-age-hours", type=int, default=DEFAULT_MAX_SOURCE_AGE_HOURS)
    args = parser.parse_args()

    try:
        check_source_freshness(args.project_root, max_source_age_hours=args.max_source_age_hours)
    except ValueError as error:
        print(f"Source freshness guard failed: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
