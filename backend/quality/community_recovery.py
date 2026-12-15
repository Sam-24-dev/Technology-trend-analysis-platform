"""Opt-in recovery contract. No extraction, scoring, copying, or publication.

The trusted caller supplies canonical summaries from this execution. Archive
hashes MUST come from an independently verified immutable Git/artifact snapshot,
not from hashing the same mutable files to manufacture evidence. No archive is
implicitly trusted or discovered. The current CLI and workflows do not opt in.
"""

import csv
import hashlib
import io
import json
import re
import stat
from pathlib import Path

from config.run_manifest_public_contract import RUN_MANIFEST_RECOVERY_VERSION as RECOVERY_MANIFEST_VERSION
from quality.degradation_policy import evaluate_recovery_policy
from reddit_source_package import (
    SCHEMAS, _unique_json_keys, inspect_historical_reddit_source_package,
    validate_reddit_source_package,
)
from quality.source_freshness import (
    FINAL_REDDIT_BRIDGES, REQUIRED_SOURCE_DATASETS, check_recovery_core_freshness,
    parse_recovery_utc, recovery_execution_time,
)


def _checked_summaries(entries, expected, reference, *, historical=False):
    if not isinstance(entries, list):
        raise ValueError("Invalid summary list")
    indexed = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"dataset", "row_count", "quality_status", "updated_at_utc"}:
            raise ValueError("Invalid summary schema")
        name = entry["dataset"]
        if not isinstance(name, str) or name not in expected or name in indexed:
            raise ValueError("Invalid summary identity")
        count = entry["row_count"]
        if type(count) is not int or count < (0 if historical else 1) or entry["quality_status"] != "pass":
            raise ValueError("Invalid summary quality or count")
        at = parse_recovery_utc(entry["updated_at_utc"])
        if at > reference or (not historical and (reference - at).total_seconds() > 192 * 3600):
            raise ValueError("Invalid summary freshness")
        indexed[name] = (count, at)
    if set(indexed) != expected:
        raise ValueError("Incomplete summary set")
    return indexed


def validate_recovery_payload(payload):
    """Check recovery semantics, not the external authenticity of its inputs."""
    try:
        if (payload.get("manifest_version") != RECOVERY_MANIFEST_VERSION
                or payload.get("quality_gate_status") != "pass_with_warnings"
                or payload.get("degraded_mode") is not True
                or payload.get("trend_score_status") != "blocked_recovery"):
            raise ValueError("Contradictory recovery identity or quality")
        state = payload.get("community_status")
        if not isinstance(state, str) or state not in ("current", "historical", "unavailable"):
            raise ValueError("Invalid community state")
        sources = ["github", "stackoverflow"] + (["reddit"] if state == "current" else [])
        if payload.get("available_sources") != sources:
            raise ValueError("Contradictory sources")
        reference = parse_recovery_utc(payload["generated_at_utc"])
        required = set(REQUIRED_SOURCE_DATASETS["github"] + REQUIRED_SOURCE_DATASETS["stackoverflow"])
        current = _checked_summaries(payload["dataset_summaries"], required | (set(FINAL_REDDIT_BRIDGES) if state == "current" else set()), reference)
        _checked_summaries(payload["historical_datasets"], set(FINAL_REDDIT_BRIDGES) if state == "historical" else set(), reference, historical=True)
        if (parse_recovery_utc(payload["source_window_start_utc"]) != min(at for _, at in current.values())
                or parse_recovery_utc(payload["source_window_end_utc"]) != reference):
            raise ValueError("Contradictory recovery window")
        totals = [payload[name] for name in ("total_repos_extraidos", "total_repos_clasificables", "so_languages_count")]
        if any(type(count) is not int or count < 0 for count in totals):
            raise ValueError("Invalid recovery totals")
        extracted, classifiable, languages = totals
        if extracted != current["github_repos_2025"][0] or classifiable > extracted or languages != current["so_volumen_preguntas"][0]:
            raise ValueError("Contradictory canonical counts")
    except (KeyError, TypeError, ValueError, OverflowError):
        return ["Invalid recovery contract, quality, counts, or time window"]
    return []


def _read(root, relative):
    path = root / relative
    for candidate in (path, *path.parents):
        attributes = getattr(candidate.lstat(), "st_file_attributes", 0)
        if candidate.is_symlink() or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Linked recovery evidence is forbidden")
        if candidate == root:
            break
    return path.read_bytes()


def _rows(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""), strict=True)
    rows = list(reader)
    headers = reader.fieldnames
    if not headers or len(headers) != len(set(headers)) or not rows or any(
        None in row or any(value is None for value in row.values()) for row in rows
    ):
        raise ValueError("Invalid canonical CSV")
    return len(rows)


def _snapshot(root, archive):
    if not isinstance(archive, dict) or set(archive) != {"git_commit", "sha256"} or not re.fullmatch(
        r"[0-9a-f]{40}", str(archive["git_commit"]),
    ):
        raise ValueError("Independent archive context required")
    paths = {"datos/" + name for name in SCHEMAS}
    paths.add("datos/source_packages/reddit/receipt.json")
    paths.update("frontend/assets/data/" + name for name, _ in FINAL_REDDIT_BRIDGES.values())
    hashes = archive["sha256"]
    if not isinstance(hashes, dict) or set(hashes) != paths:
        raise ValueError("Incomplete independent archive hashes")
    snapshot = {}
    for path, expected in hashes.items():
        data = _read(root, path)
        if not isinstance(expected, str) or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Archive identity mismatch: " + path)
        snapshot[root / path] = data
    return snapshot


def _community_summaries(root, state, archive, now):
    snapshot = _snapshot(root, archive)
    receipt = json.loads(snapshot[root / "datos/source_packages/reddit/receipt.json"], object_pairs_hook=_unique_json_keys)
    validator = validate_reddit_source_package if state == "current" else inspect_historical_reddit_source_package
    date = now.date().isoformat() if state == "current" else receipt["source_date_utc"]
    package = validator(root, date, now=now, read_bytes=snapshot.__getitem__)
    summaries = []
    for dataset, (filename, _) in FINAL_REDDIT_BRIDGES.items():
        bridge = json.loads(snapshot[root / "frontend/assets/data" / filename], object_pairs_hook=_unique_json_keys)
        expected = {"source": "reddit", "mode": "source_package", "source_date_utc": package["source_date_utc"]}
        if bridge.get("source_provenance") != expected or bridge.get("source_updated_at_utc") != package["extraction_finished_at_utc"]:
            raise ValueError("Contradictory archive provenance")
        timestamp = bridge["source_updated_at_utc"]
        if parse_recovery_utc(timestamp) > now:
            raise ValueError("Future archive timestamp")
        # The intersection is bound by its own independently trusted bridge hash,
        # not inferred from the receipt that covers only the two source CSVs.
        count_field = "framework_count" if dataset.startswith("reddit_sentimiento") else "topic_count" if dataset.startswith("reddit_temas") else "item_count"
        count = bridge.get(count_field)
        if type(count) is not int or count < 0:
            raise ValueError("Missing canonical archive count")
        items_field = "frameworks" if dataset.startswith("reddit_sentimiento") else "latest_topics" if dataset.startswith("reddit_temas") else "latest_items"
        if not isinstance(bridge.get(items_field), list) or len(bridge[items_field]) != count:
            raise ValueError("Contradictory canonical archive count")
        if dataset != "reddit_sentimiento_frameworks" and bridge.get("latest_snapshot_date") != package["source_date_utc"]:
            raise ValueError("Contradictory archive date")
        if dataset != "interseccion_github_reddit" and count != _rows(snapshot[root / "datos" / (dataset + ".csv")]):
            raise ValueError("Archive row count mismatch")
        summaries.append(dict(dataset=dataset, row_count=count, quality_status="pass", updated_at_utc=timestamp))
    return summaries


def build_recovery_manifest(root, *, community_state, canonical_summaries, archive=None, clock=None):
    """Build an explicit recovery payload; v1 scoring is always blocked here.

    Operational publication must use this exact current dataset allowlist, never
    blindly stage the workspace or reinterpret historical_datasets as current.
    That workflow integration belongs to a later, separately authorized change.
    """
    root = Path(root)
    now = recovery_execution_time(clock)
    evaluate_recovery_policy(
        dict(github=True, stackoverflow=True, reddit=community_state == "current"), community_state=community_state,
    )
    check_recovery_core_freshness(canonical_summaries, clock=lambda: now)
    required = set(REQUIRED_SOURCE_DATASETS["github"] + REQUIRED_SOURCE_DATASETS["stackoverflow"])
    if not isinstance(canonical_summaries, list) or {s.get("dataset") for s in canonical_summaries} != required:
        raise ValueError("Only required core datasets may enter recovery; no Trend Score v1")
    summaries = []
    core_data = {}
    for summary in canonical_summaries:
        if set(summary) != {"dataset", "row_count", "quality_status", "updated_at_utc"}:
            raise ValueError("Invalid canonical summary schema")
        data = _read(root, "datos/latest/" + summary["dataset"] + ".csv")
        if type(summary["row_count"]) is not int or summary["row_count"] != _rows(data) or summary["quality_status"] != "pass":
            raise ValueError("Invalid canonical row count or quality")
        summaries.append(dict(summary))
        core_data[summary["dataset"]] = data
    if community_state == "unavailable":
        if archive is not None:
            raise ValueError("Cannot present archive as unavailable")
        community = []
    else:
        community = _community_summaries(root, community_state, archive, now)
    if community_state == "current":
        summaries.extend(community)
    from config.run_manifest_public_contract import GITHUB_NON_CLASSIFIABLE_LANGUAGE_TAGS, _normalize_language_for_classification
    repos = list(csv.DictReader(io.StringIO(core_data["github_repos_2025"].decode("utf-8"))))
    if any(not isinstance(row.get("language"), str) for row in repos):
        raise ValueError("Missing canonical repository language")
    classifiable = sum(_normalize_language_for_classification(row["language"]) not in GITHUB_NON_CLASSIFIABLE_LANGUAGE_TAGS for row in repos)
    return {
        "manifest_version": RECOVERY_MANIFEST_VERSION,
        "generated_at_utc": now.isoformat().replace("+00:00", "Z"),
        "source_window_start_utc": min((s["updated_at_utc"] for s in summaries), key=parse_recovery_utc),
        "source_window_end_utc": now.isoformat().replace("+00:00", "Z"),
        "quality_gate_status": "pass_with_warnings", "degraded_mode": True,
        "available_sources": ["github", "stackoverflow"] + (["reddit"] if community_state == "current" else []),
        "dataset_summaries": sorted(summaries, key=lambda s: s["dataset"]),
        "community_status": community_state,
        "historical_datasets": community if community_state == "historical" else [],
        "trend_score_status": "blocked_recovery",
        "notes": "Recovery contract; no new Trend Score v1. Archive context: " + (archive["git_commit"] if archive else "none"),
        "total_repos_extraidos": len(repos), "total_repos_clasificables": classifiable,
        "so_languages_count": next(s["row_count"] for s in summaries if s["dataset"] == "so_volumen_preguntas"),
    }
