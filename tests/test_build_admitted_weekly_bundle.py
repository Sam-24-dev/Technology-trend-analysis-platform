"""Exercise source handoff through real admission and recovery generators."""

import hashlib
import io
import json
import stat
import zipfile

import pytest
from exceptions import ETLValidationError
from quality.source_freshness import REQUIRED_SOURCE_DATASETS

from scripts import build_admitted_weekly_bundle as builder
from scripts.build_admitted_weekly_bundle import build_admitted_weekly_bundle
from tests.test_community_recovery_manifest import archive as make_historical_fixture
from tests.test_etl_run_admission import EXPECTED

pytest_plugins = ["tests.test_core_recovery_bundle", "tests.test_etl_run_admission"]


@pytest.fixture
def source_snapshot(realistic_core, api):
    root, context, hashes, _ = realistic_core
    api["jobs"][2]["conclusion"] = "skipped"
    api["artifacts"] = [a for a in api["artifacts"] if not a["name"].startswith("reddit-data-")]
    artifacts, evidence = {}, {}
    for source, artifact_id in (("github", 101), ("stackoverflow", 102)):
        required = REQUIRED_SOURCE_DATASETS[source]
        names = [f"datos/latest/{name}.csv" for name in required]
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name in names:
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | 0o644) << 16
                archive.writestr(entry, (root / name).read_bytes())
        payload = buffer.getvalue()
        next(a for a in api["artifacts"] if a["id"] == artifact_id)["digest"] = "sha256:" + hashlib.sha256(payload).hexdigest()
        artifacts[source] = {"id": artifact_id, "archive": payload}
        evidence[source] = {"sha256": {name: hashes[name] for name in names},
                            "summaries": [s.copy() for s in context["canonical_summaries"]
                                          if s["dataset"] in required]}
    return context, artifacts, evidence


def test_real_admission_builds_ui_bundle_without_reddit(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    output = tmp_path / "bundle"
    result = build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
        source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"])
    manifest = json.loads((output / "frontend/assets/data/run_manifest.json").read_bytes())
    assert manifest["available_sources"] == ["github", "stackoverflow"]
    assert manifest["community_status"] == "unavailable"
    assert manifest["trend_score_status"] == "blocked_recovery"
    assert len(result.artifacts) == 2
    assert not any("reddit" in p.name or "trend_score" in p.name for p in output.rglob("*"))


def test_historical_evidence_is_independent_and_preserves_original_date(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    historical = tmp_path / "historical"
    historical.mkdir()
    proof, _ = make_historical_fixture(historical)
    output = tmp_path / "bundle"
    build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
        source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"],
        historical_root=historical, historical_archive=proof)
    manifest = json.loads((output / "frontend/assets/data/run_manifest.json").read_bytes())
    assert manifest["community_status"] == "historical"
    assert {s["updated_at_utc"] for s in manifest["historical_datasets"]} == {"2026-11-16T03:00:00Z"}
    assert manifest["trend_score_status"] == "blocked_recovery"


@pytest.mark.parametrize("historical", [False, True])
@pytest.mark.parametrize("consumer", ["home", "runner", "restore"])
def test_legacy_home_fixture_is_independent_of_recovery_assets(
        source_snapshot, api, tmp_path, monkeypatch, historical, consumer):
    from config.run_manifest_public_contract import validate_public_run_manifest
    from tests import test_export_history_json as legacy
    from tests import test_local_reddit_runner as local
    from tests import test_restore_reddit_baseline as restore

    context, artifacts, evidence = source_snapshot
    history, proof = None, None
    if historical:
        history = tmp_path / "historical"
        history.mkdir()
        proof, _ = make_historical_fixture(history)
    output = tmp_path / "bundle"
    build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
        source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"],
        historical_root=history, historical_archive=proof)
    manifest = json.loads((output / "frontend/assets/data/run_manifest.json").read_bytes())
    assert validate_public_run_manifest(manifest) == (True, [])
    assert manifest["community_status"] == ("historical" if historical else "unavailable")
    assert manifest["available_sources"] == ["github", "stackoverflow"]
    assert manifest["trend_score_status"] == "blocked_recovery"
    if historical:
        assert {s["updated_at_utc"] for s in manifest["historical_datasets"]} == {"2026-11-16T03:00:00Z"}
    else:
        assert manifest["historical_datasets"] == []
        assert not any("reddit" in p.name or "trend_score" in p.name for p in output.rglob("*"))
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in output.rglob("*") if p.is_file()}
    monkeypatch.setattr(legacy, "__file__", str(output / "tests/test_export_history_json.py"))
    monkeypatch.setattr(local, "PROJECT_ROOT", output)
    monkeypatch.setattr(restore, "__file__", str(output / "tests/test_restore_reddit_baseline.py"))
    fixture = tmp_path / "legacy"
    fixture.mkdir()
    if consumer == "home":
        legacy.test_rebuild_home_highlights_from_bridges_only_writes_home(fixture)
    elif consumer == "runner":
        local.test_source_runner_leaves_home_rebuild_to_remote_final_bridges(fixture)
    else:
        restore.test_restore_reddit_bridges_rebuilds_home_in_frontend_and_remote_assets(fixture, monkeypatch)
    assert {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in output.rglob("*") if p.is_file()} == before


def test_corrupt_historical_is_not_silently_unavailable(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    historical = tmp_path / "historical"
    historical.mkdir()
    proof, _ = make_historical_fixture(historical)
    (historical / "frontend/assets/data/reddit_interseccion_history.json").write_bytes(b"corrupt")
    output = tmp_path / "bundle"
    with pytest.raises(ValueError, match="Archive identity mismatch"):
        build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
            source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"],
            historical_root=historical, historical_archive=proof)
    assert not output.exists()


@pytest.mark.parametrize("defect", ["source_failure", "artifact_digest", "wrong_attempt", "missing",
                                    "modified_evidence", "duplicate_summary", "invalid_summary"])
def test_invalid_source_never_creates_public_bundle(source_snapshot, api, tmp_path, defect):
    context, artifacts, evidence = source_snapshot
    if defect == "source_failure":
        api["jobs"][0]["conclusion"] = "failure"
    elif defect == "artifact_digest":
        artifacts["github"]["archive"] += b"corrupt"
    elif defect == "wrong_attempt":
        api["run"]["run_attempt"] = 2
    elif defect == "missing":
        del artifacts["stackoverflow"]
    elif defect == "modified_evidence":
        key = next(iter(evidence["github"]["sha256"]))
        evidence["github"]["sha256"][key] = "0" * 64
    elif defect == "duplicate_summary":
        evidence["github"]["summaries"].append(evidence["github"]["summaries"][0])
    else:
        evidence["github"]["summaries"][0]["dataset"] = []
    output = tmp_path / "bundle"
    with pytest.raises(ValueError):
        build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
            source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"])
    assert not output.exists()


def test_existing_destination_is_not_overwritten(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    output = tmp_path / "bundle"
    output.mkdir()
    marker = output / "owner.txt"
    marker.write_text("preserve")
    with pytest.raises(ValueError, match="destination"):
        build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
            source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"])
    assert marker.read_text() == "preserve"


def test_linked_destination_parent_is_rejected(source_snapshot, api, tmp_path, monkeypatch):
    context, artifacts, evidence = source_snapshot
    output = tmp_path / "bundle"
    original = builder._reject_linked_output
    def reject(path):
        if path == output:
            raise ETLValidationError("Linked recovery output is forbidden")
        return original(path)
    monkeypatch.setattr(builder, "_reject_linked_output", reject)
    with pytest.raises(ETLValidationError, match="Linked"):
        build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
            source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"])
    assert not output.exists()


def test_verification_failure_does_not_promote_partial_bundle(source_snapshot, api, tmp_path, monkeypatch):
    context, artifacts, evidence = source_snapshot
    output = tmp_path / "bundle"
    def fail(*args, **kwargs):
        raise OSError("synthetic verification failure")
    monkeypatch.setattr(builder, "verify_weekly_bundle_content", fail)
    with pytest.raises(OSError, match="verification failure"):
        build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
            source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"])
    assert not output.exists()


def test_mutated_generated_bundle_is_not_promoted(source_snapshot, api, tmp_path, monkeypatch):
    context, artifacts, evidence = source_snapshot
    output = tmp_path / "bundle"
    original = builder.build_core_recovery_bundle
    def mutate(source, destination, **kwargs):
        result = original(source, destination, **kwargs)
        (destination / "datos/latest/so_volumen_preguntas.csv").write_bytes(b"tampered")
        return result
    monkeypatch.setattr(builder, "build_core_recovery_bundle", mutate)
    with pytest.raises(ValueError, match="differs from trusted sources"):
        build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
            source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"])
    assert not output.exists()


def test_mutation_after_verification_is_not_promoted(source_snapshot, api, tmp_path, monkeypatch):
    context, artifacts, evidence = source_snapshot
    output = tmp_path / "bundle"
    original = builder.admit
    calls = 0
    def mutate_on_recheck(*args, **kwargs):
        nonlocal calls
        calls += 1
        result = original(*args, **kwargs)
        if calls == 2:
            candidate = next(tmp_path.glob("weekly-source-*/bundle"))
            (candidate / "datos/latest/so_volumen_preguntas.csv").write_bytes(b"tampered")
        return result
    monkeypatch.setattr(builder, "admit", mutate_on_recheck)
    with pytest.raises(ValueError, match="changed before promotion"):
        build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
            source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"])
    assert not output.exists()


def test_failed_before_promotion_guard_does_not_publish(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    output = tmp_path / "bundle"
    with pytest.raises(ValueError, match="guard did not pass"):
        build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
            source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"],
            before_promotion=lambda: False)
    assert not output.exists()
