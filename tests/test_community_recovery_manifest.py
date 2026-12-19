"""Synthetic recovery snapshots: no Git, subprocesses, or network."""

import hashlib
import json
from datetime import datetime, timedelta, timezone

import pytest

from config.run_manifest_public_contract import (
    build_public_run_manifest_from_filesystem, validate_public_run_manifest,
)
from generate_run_manifest import generate_manifest_from_final_bridges
from reddit_source_package import validate_reddit_source_package
from scripts.check_source_freshness import FINAL_REDDIT_BRIDGES, REQUIRED_SOURCE_DATASETS
from tests.test_community_historical_package import FINISH, ROOT, package


NOW = datetime(2026, 12, 14, tzinfo=timezone.utc)
GITHUB_MONTHLY_FIXTURE = b"framework,month,commits\nReact,2026-12,0\n"


@pytest.fixture
def core(tmp_path):
    latest = tmp_path / "datos/latest"
    latest.mkdir(parents=True)
    summaries = []
    for source in ("github", "stackoverflow"):
        for dataset in REQUIRED_SOURCE_DATASETS[source]:
            data = (b"language\nPython\n" if dataset == "github_repos_2025" else
                    GITHUB_MONTHLY_FIXTURE if dataset == "github_commits_frameworks_monthly" else b"value\n1\n")
            (latest / (dataset + ".csv")).write_bytes(data)
            summaries.append(dict(dataset=dataset, row_count=1, quality_status="pass", updated_at_utc="2026-12-14T00:00:00Z"))
    return tmp_path, dict(community_state="unavailable", canonical_summaries=summaries, clock=lambda: NOW)


def archive(root):
    frozen = {root / path.relative_to(ROOT): data for path, data in package().items()}
    for dataset, (filename, _) in FINAL_REDDIT_BRIDGES.items():
        field = "framework_count" if dataset.startswith("reddit_sentimiento") else "topic_count" if dataset.startswith("reddit_temas") else "item_count"
        items_field = "frameworks" if dataset.startswith("reddit_sentimiento") else "latest_topics" if dataset.startswith("reddit_temas") else "latest_items"
        bridge = {field: 1, items_field: [{}], "dataset": dataset, "latest_snapshot_date": "2026-11-16",
                  "source_updated_at_utc": "2026-11-16T03:00:00Z",
                  "source_provenance": dict(source="reddit", mode="source_package", source_date_utc="2026-11-16")}
        frozen[root / "frontend/assets/data" / filename] = json.dumps(bridge).encode()
    # Expected hashes represent a separately pinned trusted snapshot in this fixture.
    context = {"git_commit": "a" * 40, "sha256": {p.relative_to(root).as_posix(): hashlib.sha256(b).hexdigest() for p, b in frozen.items()}}
    for path, data in frozen.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return context, frozen


def test_explicit_unavailable_writes_valid_manifest_without_mtime_or_score(core):
    root, context = core
    (root / "datos/latest/trend_score.csv").write_text("stale score must not be advertised")
    output = root / "frontend/assets/data"
    result = generate_manifest_from_final_bridges(root, output_dirs=[output], require_metadata=True, recovery=context)
    assert result["valid"] is True
    payload = json.loads((output / "run_manifest.json").read_bytes())
    assert payload["available_sources"] == ["github", "stackoverflow"]
    assert payload["community_status"] == "unavailable"
    assert payload["historical_datasets"] == []
    assert payload["trend_score_status"] == "blocked_recovery"
    assert not any(s["dataset"] == "trend_score" for s in payload["dataset_summaries"])
    assert payload["total_repos_extraidos"] == payload["total_repos_clasificables"] == payload["so_languages_count"] == 1


def test_november_regression_with_independently_pinned_source_package(core):
    root, context = core
    proof, frozen = archive(root)
    context.update(community_state="historical", archive=proof)
    payload = build_public_run_manifest_from_filesystem(root, recovery=context)
    assert validate_public_run_manifest(payload) == (True, [])
    assert payload["community_status"] == "historical"
    assert payload["available_sources"] == ["github", "stackoverflow"]
    assert {s["updated_at_utc"] for s in payload["historical_datasets"]} == {"2026-11-16T03:00:00Z"}
    assert not any(s["dataset"].startswith("reddit") or s["dataset"].startswith("interseccion") for s in payload["dataset_summaries"])
    assert all(path.read_bytes() == data for path, data in frozen.items())
    with pytest.raises(ValueError, match="explicit validated package context"):
        build_public_run_manifest_from_filesystem(root)


@pytest.mark.parametrize("defect", ["no_context", "corrupt", "contradictory", "missing_hash", "wrong_date", "count", "unavailable_proof"])
def test_archive_proof_is_required_and_integrity_errors_never_become_unavailable(core, defect):
    root, context = core
    proof, _ = archive(root)
    context.update(community_state="historical", archive=proof)
    name = "frontend/assets/data/reddit_interseccion_history.json"
    if defect == "no_context":
        del context["archive"]
    elif defect == "missing_hash":
        del proof["sha256"][name]
    elif defect == "unavailable_proof":
        context["community_state"] = "unavailable"
    elif defect == "corrupt":
        (root / "datos/reddit_temas_emergentes.csv").write_bytes(b"corrupt")
    else:
        payload = json.loads((root / name).read_bytes())
        if defect == "contradictory":
            payload["source_provenance"]["source"] = "other"
        elif defect == "wrong_date":
            payload["latest_snapshot_date"] = "2026-12-14"
        else:
            payload["item_count"] = 2
        data = json.dumps(payload).encode()
        (root / name).write_bytes(data)
        proof["sha256"][name] = hashlib.sha256(data).hexdigest()
    with pytest.raises((ValueError, OSError)):
        build_public_run_manifest_from_filesystem(root, recovery=context)


def test_current_valid_package_is_not_a_backdated_history(core):
    root, context = core
    proof, _ = archive(root)
    context.update(community_state="current", archive=proof, clock=lambda: FINISH + timedelta(hours=1))
    for item in context["canonical_summaries"]:
        item["updated_at_utc"] = "2026-11-16T03:00:00Z"
    payload = build_public_run_manifest_from_filesystem(root, recovery=context)
    assert payload["available_sources"] == ["github", "stackoverflow", "reddit"]
    assert payload["historical_datasets"] == []
    context["clock"] = lambda: NOW
    for item in context["canonical_summaries"]:
        item["updated_at_utc"] = "2026-12-14T00:00:00Z"
    with pytest.raises(ValueError, match="Invalid Reddit source package"):
        build_public_run_manifest_from_filesystem(root, recovery=context)


@pytest.mark.parametrize("defect", ["old", "no_timestamp", "rows", "failed", "score", "duplicate"])
def test_recovery_rejects_false_current_canonical_metadata(core, defect):
    root, context = core
    summary = context["canonical_summaries"][0]
    if defect == "old":
        summary["updated_at_utc"] = "2026-10-26T15:30:27Z"
    elif defect == "no_timestamp":
        del summary["updated_at_utc"]
    elif defect == "rows":
        summary["row_count"] = 2
    elif defect == "failed":
        summary["quality_status"] = "fail"
    elif defect == "duplicate":
        context["canonical_summaries"].append(dict(summary))
    else:
        context["canonical_summaries"].append(dict(summary, dataset="trend_score"))
    with pytest.raises(ValueError):
        build_public_run_manifest_from_filesystem(root, recovery=context)


def test_classifiable_count_reuses_legacy_empty_language_semantics(core):
    root, context = core
    (root / "datos/latest/github_repos_2025.csv").write_bytes(b"name,language\na,\nb,Python\n")
    next(s for s in context["canonical_summaries"] if s["dataset"] == "github_repos_2025")["row_count"] = 2
    payload = build_public_run_manifest_from_filesystem(root, recovery=context)
    assert payload["total_repos_extraidos"] == 2
    assert payload["total_repos_clasificables"] == 1


@pytest.mark.parametrize("defect", ["timestamp", "generated", "reddit", "missing", "duplicate", "score", "partial"])
def test_public_validator_rejects_mutated_recovery_payload(core, defect):
    root, context = core
    payload = build_public_run_manifest_from_filesystem(root, recovery=context)
    current = payload["dataset_summaries"]
    if defect == "timestamp":
        current[0]["updated_at_utc"] = "2026-12-14X00:00:00Z"
    elif defect == "generated":
        payload["generated_at_utc"] = "2026-12-14Z"
    elif defect in ("reddit", "score"):
        current.append(dict(current[0], dataset="reddit_temas_emergentes" if defect == "reddit" else "trend_score"))
    elif defect == "missing":
        current.pop()
    elif defect == "duplicate":
        current.append(dict(current[0]))
    else:
        del payload["trend_score_status"]
    valid, errors = validate_public_run_manifest(payload)
    assert not valid and errors


def test_json_schema_requires_complete_recovery_field_group():
    from config.run_manifest_public_contract import load_public_manifest_schema

    schema = load_public_manifest_schema()
    assert schema["allOf"][0]["then"]["required"] == ["community_status", "historical_datasets", "trend_score_status"]


def test_legacy_valid_three_source_package_path_is_unchanged(core, monkeypatch):
    import config.run_manifest_public_contract as contract
    from reddit_source_package import validate_reddit_source_package

    root, _ = core
    archive(root)
    latest = root / "datos/latest"
    for name in ("reddit_sentimiento_frameworks.csv", "reddit_temas_emergentes.csv"):
        (latest / name).write_bytes((root / "datos" / name).read_bytes())
    (latest / "interseccion_github_reddit.csv").write_bytes(b"tecnologia,ranking_github,ranking_reddit\nPython,1,1\n")
    # Retain the real validator and inject only its execution clock.
    monkeypatch.setattr(contract, "validate_reddit_source_package", lambda root, date:
                        validate_reddit_source_package(root, date, now=FINISH + timedelta(hours=1)))
    payload = build_public_run_manifest_from_filesystem(root, reddit_source_package_date_utc="2026-11-16")
    assert validate_public_run_manifest(payload) == (True, [])
    assert payload["available_sources"] == ["github", "stackoverflow", "reddit"]
    assert payload["manifest_version"] == "1.0.0"
    assert "community_status" not in payload and "trend_score_status" not in payload


MUTATIONS = (
    "downgrade", "legacy_version", "foreign_version", "quality", "repos_count",
    "classifiable", "so_count", "window_late", "window_ancient", "history_list_name",
)


def mutate_contract(payload, defect):
    """Mutate an originally valid recovery document for both validators."""
    current = payload["dataset_summaries"]
    if defect == "downgrade":
        for field in ("community_status", "historical_datasets", "trend_score_status"):
            del payload[field]
        current.append(dict(current[0], dataset="trend_score"))
    elif defect in ("legacy_version", "foreign_version"):
        payload["manifest_version"] = "1.0.0" if defect == "legacy_version" else "2.0.0"
    elif defect == "quality":
        current[0]["quality_status"] = "fail"
        payload.update(quality_gate_status="pass", degraded_mode=False)
    elif defect in ("repos_count", "so_count"):
        name = "github_repos_2025" if defect == "repos_count" else "so_volumen_preguntas"
        next(s for s in current if s["dataset"] == name)["row_count"] = 22
    elif defect == "classifiable":
        payload["total_repos_clasificables"] = payload["total_repos_extraidos"] + 1
    elif defect == "window_late":
        current[0]["updated_at_utc"] = "2026-12-12T00:00:00Z"
    elif defect == "window_ancient":
        payload["source_window_start_utc"] = "2000-01-01T00:00:00Z"
    else:
        payload.update(community_status="historical", historical_datasets=[dict(current[0], dataset=[])])


@pytest.mark.parametrize("defect", MUTATIONS)
def test_independent_manifest_mutations_are_rejected(core, defect):
    root, context = core
    payload = build_public_run_manifest_from_filesystem(root, recovery=context)
    assert validate_public_run_manifest(payload) == (True, [])
    mutate_contract(payload, defect)
    valid, errors = validate_public_run_manifest(payload)
    assert not valid and errors


@pytest.mark.parametrize("field", ["dataset", "row_count", "quality_status", "updated_at_utc"])
@pytest.mark.parametrize("value", [None, {}, [], True])
def test_recovery_wrong_summary_types_return_errors(core, field, value):
    root, context = core
    proof, _ = archive(root)
    payload = build_public_run_manifest_from_filesystem(root, recovery=dict(context, community_state="historical", archive=proof))
    for entries in (payload["dataset_summaries"], payload["historical_datasets"]):
        original = entries[0][field]
        entries[0][field] = value
        valid, errors = validate_public_run_manifest(payload)
        assert not valid and errors
        entries[0][field] = original


@pytest.mark.parametrize("field", ["quality_gate_status", "available_sources", "quality_status"])
def test_legacy_type_errors_do_not_echo_values(core, field):
    root, context = core
    payload = build_public_run_manifest_from_filesystem(root, recovery=context)
    for name in ("community_status", "historical_datasets", "trend_score_status"):
        del payload[name]
    payload["manifest_version"] = "1.0.0"
    value = {"sentinel": "DO_NOT_ECHO"}
    if field == "quality_status":
        payload["dataset_summaries"][0][field] = value
    elif field == "available_sources":
        payload[field] = [value]
    else:
        payload[field] = value
    valid, errors = validate_public_run_manifest(payload)
    assert not valid and errors
    assert "DO_NOT_ECHO" not in " ".join(errors)


@pytest.mark.parametrize("version", ["1.0.0", "1.2.0", "2.0.0"])
def test_nonrecovery_semver_acceptance_is_preserved(core, version):
    root, context = core
    payload = build_public_run_manifest_from_filesystem(root, recovery=context)
    for name in ("community_status", "historical_datasets", "trend_score_status"):
        del payload[name]
    payload["manifest_version"] = version
    assert validate_public_run_manifest(payload) == (True, [])

@pytest.mark.parametrize("elapsed,valid", [
    (timedelta(hours=1), True),
    (timedelta(hours=20, minutes=59, seconds=59), True),
    (timedelta(hours=21), True),
    (timedelta(hours=24), True),
    (timedelta(hours=192), True),
    (timedelta(hours=192, seconds=1), False),
    (timedelta(seconds=-1), False),
], ids=["same_day", "before_midnight", "at_midnight", "24_hours", "192_hours", "over_192", "future"])
def test_current_package_identity_and_freshness_agree(core, elapsed, valid):
    root, context = core
    proof, frozen = archive(root)
    source_date = "2026-11-16"
    timestamp = "2026-11-16T03:00:00Z"
    context.update(community_state="current", archive=proof, clock=lambda: FINISH)
    for summary in context["canonical_summaries"]:
        summary["updated_at_utc"] = timestamp
    public = build_public_run_manifest_from_filesystem(root, recovery=context)
    now = FINISH + elapsed
    context["clock"] = lambda: now
    reference = now.isoformat().replace("+00:00", "Z")
    for summary in context["canonical_summaries"]:
        summary["updated_at_utc"] = reference
    public["generated_at_utc"] = public["source_window_end_utc"] = reference
    for summary in public["dataset_summaries"]:
        if summary["dataset"] not in FINAL_REDDIT_BRIDGES:
            summary["updated_at_utc"] = reference
    public["source_window_start_utc"] = min(s["updated_at_utc"] for s in public["dataset_summaries"])
    assert validate_public_run_manifest(public)[0] is valid
    if valid:
        package = validate_reddit_source_package(root, source_date, now=now)
        assert package["source_date_utc"] == source_date
        assert package["extraction_finished_at_utc"] == timestamp
        assert build_public_run_manifest_from_filesystem(root, recovery=context) == public
        assert public["historical_datasets"] == []
        if now.date().isoformat() != source_date:
            with pytest.raises(ValueError, match="Invalid Reddit source package"):
                validate_reddit_source_package(root, now.date().isoformat(), now=now)
    else:
        with pytest.raises(ValueError, match="Invalid Reddit source package"):
            validate_reddit_source_package(root, source_date, now=now)
        with pytest.raises(ValueError, match="Invalid Reddit source package"):
            build_public_run_manifest_from_filesystem(root, recovery=context)
    assert all(path.read_bytes() == data for path, data in frozen.items())


@pytest.mark.parametrize("defect", ["receipt_date", "invalid_timestamp", "provenance", "hash"])
def test_current_package_after_midnight_keeps_identity_checks(core, defect):
    root, context = core
    proof, frozen = archive(root)
    relative = "datos/source_packages/reddit/receipt.json" if defect in ("receipt_date", "invalid_timestamp") else "frontend/assets/data/reddit_interseccion_history.json"
    path = root / relative
    if defect == "hash":
        proof["sha256"][relative] = "0" * 64
    else:
        data = json.loads(path.read_bytes())
        if defect == "receipt_date":
            data["source_date_utc"] = "2026-11-17"
        elif defect == "invalid_timestamp":
            data["extraction_finished_at_utc"] = "2026-11-16Z"
        else:
            data["source_provenance"]["source_date_utc"] = "2026-11-17"
        path.write_bytes(json.dumps(data).encode())
        proof["sha256"][relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    now = FINISH + timedelta(hours=24)
    context.update(community_state="current", archive=proof, clock=lambda: now)
    for summary in context["canonical_summaries"]:
        summary["updated_at_utc"] = now.isoformat().replace("+00:00", "Z")
    before = {path: path.read_bytes() for path in frozen}
    with pytest.raises(ValueError):
        build_public_run_manifest_from_filesystem(root, recovery=context)
    assert all(path.read_bytes() == data for path, data in before.items())
