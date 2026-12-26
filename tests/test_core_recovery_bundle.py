"""Isolated synthetic tests for the recovery core bundle."""

import hashlib
import io
import json
import os
import stat
import zipfile
from datetime import datetime, timedelta

import pytest
from config.run_manifest_public_contract import validate_public_run_manifest
from quality import core_recovery_bundle
from quality.core_recovery_bundle import CORE_PATHS, build_core_recovery_bundle
from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS
from scripts.check_weekly_bundle_content import verify_weekly_bundle_content
from scripts.check_weekly_recovery_bundle import check_weekly_recovery_bundle

from tests.test_community_recovery_manifest import GITHUB_MONTHLY_FIXTURE, NOW
from tests.test_community_recovery_manifest import archive as make_historical_fixture
from tests.test_etl_run_admission import EXPECTED

pytest_plugins = ["tests.test_community_recovery_manifest", "tests.test_etl_run_admission"]


def frozen_hashes():
    return {
        name: hashlib.sha256(
            b"language\nPython\n" if name.endswith("github_repos_2025.csv") else
            GITHUB_MONTHLY_FIXTURE if name.endswith("github_commits_frameworks_monthly.csv") else b"value\n1\n"
        ).hexdigest()
        for name in CORE_PATHS
    }


def build(root, output, context, hashes):
    return build_core_recovery_bundle(
        root, output, summaries=context["canonical_summaries"],
        expected_sha256=hashes, clock=context["clock"],
    )


def test_unavailable_bundle_uses_only_pinned_inputs(core, tmp_path):
    root, context = core
    hashes = frozen_hashes()
    (root / "datos/latest/trend_score.csv").write_text("stale score")
    (root / "datos/latest/reddit_sentimiento_frameworks.csv").write_text("stale reddit")
    target = tmp_path.parent / (tmp_path.name + "-bundle")
    build(root, target, context, hashes)
    manifest = json.loads((target / "frontend/assets/data/run_manifest.json").read_bytes())
    assert validate_public_run_manifest(manifest) == (True, [])
    assert manifest["community_status"] == "unavailable"
    assert manifest["trend_score_status"] == "blocked_recovery"
    assert {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()} == (
        set(CORE_PATHS) | {"frontend/assets/data/run_manifest.json"}
    )
    again = tmp_path.parent / (tmp_path.name + "-again")
    build(root, again, context, hashes)
    assert all((target / name).read_bytes() == (again / name).read_bytes() for name in CORE_PATHS)
    assert (target / "frontend/assets/data/run_manifest.json").read_bytes() == (
        again / "frontend/assets/data/run_manifest.json"
    ).read_bytes()
    (root / CORE_PATHS[0]).write_bytes(b"value\n2\n")
    with pytest.raises(ValueError, match="identity mismatch"):
        build(root, tmp_path.parent / (tmp_path.name + "-tampered"), context, hashes)


@pytest.mark.parametrize("defect", ["missing_hash", "missing_file", "stale", "future", "duplicate"])
def test_rejects_invalid_evidence(core, tmp_path, defect):
    root, context = core
    hashes = frozen_hashes()
    summaries = context["canonical_summaries"]
    if defect == "missing_hash":
        hashes.pop(CORE_PATHS[0])
    elif defect == "missing_file":
        (root / CORE_PATHS[0]).unlink()
    elif defect == "stale":
        summaries[0]["updated_at_utc"] = (NOW - timedelta(hours=192, seconds=1)).isoformat().replace("+00:00", "Z")
    elif defect == "future":
        summaries[0]["updated_at_utc"] = (NOW + timedelta(seconds=1)).isoformat().replace("+00:00", "Z")
    else:
        summaries.append(dict(summaries[0]))
    with pytest.raises((ValueError, OSError)):
        build(root, tmp_path.parent / (tmp_path.name + "-invalid"), context, hashes)


def test_rejects_destination_mutation_during_generation(core, tmp_path, monkeypatch):
    root, context = core
    generator = core_recovery_bundle.generate_manifest_from_final_bridges

    def mutate_after_generation(destination, **kwargs):
        result = generator(destination, **kwargs)
        (destination / CORE_PATHS[0]).write_bytes(b"value\n2\n")
        return result

    monkeypatch.setattr(core_recovery_bundle, "generate_manifest_from_final_bridges", mutate_after_generation)
    target = tmp_path.parent / (tmp_path.name + "-mutated")
    with pytest.raises(ValueError, match="Bundle core identity mismatch"):
        build(root, target, context, frozen_hashes())
    assert not (target / "frontend/assets/data/run_manifest.json").exists()


def test_rejects_valid_but_contradictory_generated_manifest(core, tmp_path, monkeypatch):
    root, context = core
    generator = core_recovery_bundle.generate_manifest_from_final_bridges

    def mutate_manifest(destination, **kwargs):
        result = generator(destination, **kwargs)
        path = destination / "frontend/assets/data/run_manifest.json"
        payload = json.loads(path.read_bytes())
        payload["dataset_summaries"][0]["updated_at_utc"] = "2026-12-13T23:00:00Z"
        # Preserve structural and semantic validity, while contradicting trusted summaries.
        payload["source_window_start_utc"] = "2026-12-13T23:00:00Z"
        assert validate_public_run_manifest(payload) == (True, [])
        path.write_text(json.dumps(payload), encoding="utf-8")
        return result

    monkeypatch.setattr(core_recovery_bundle, "generate_manifest_from_final_bridges", mutate_manifest)
    target = tmp_path.parent / (tmp_path.name + "-bad-manifest")
    with pytest.raises(ValueError, match="does not match trusted inputs"):
        build(root, target, context, frozen_hashes())
    assert not (target / "frontend/assets/data/run_manifest.json").exists()


@pytest.fixture
def realistic_core(core):
    root, context = core
    samples = {
        "github_repos_2025": b"repo_name,language,stars,forks,created_at\nexample,Python,100,2,2025-01-01\n",
        "github_ai_repos_insights": b"total_repos_analizados,repos_ai_detectados,porcentaje_ai,mes_pico_ai,repos_mes_pico_ai,top_keywords_ai,top_repos_ai\n1,1,100,2025-01,1,ai,example\n",
        "github_lenguajes": b"lenguaje,repos_count,porcentaje\nPython,1,100\n",
        "github_commits_frameworks": b"framework,commits_2025\nReact,42\n",
        "github_commits_frameworks_monthly": b"framework,month,commits\nReact,2026-01,42\n",
        "github_correlacion": b"repo_name,stars,contributors\nexample,100,3\n",
        "so_volumen_preguntas": b"lenguaje,preguntas_nuevas_2025\nPython,12\n",
        "so_tasa_aceptacion": b"tecnologia,total_preguntas,respuestas_aceptadas,tasa_aceptacion_pct\nPython,12,6,50\n",
        "so_tendencias_mensuales": b"mes,Python\n2026-01,12\n",
    }
    hashes = frozen_hashes()
    for dataset, data in samples.items():
        path = "datos/latest/" + dataset + ".csv"
        hashes[path] = hashlib.sha256(data).hexdigest()
        (root / path).write_bytes(data)
        os.utime(root / path, (946684800, 946684800))
    for i, summary in enumerate(context["canonical_summaries"]):
        summary["updated_at_utc"] = f"2026-12-13T{10 + i:02d}:00:00Z"
    return root, context, hashes, samples


@pytest.mark.parametrize(
    ("month", "commits", "rejected"),
    [("2027-01", 0, True), ("2027-01", 42, True),
     ("2026-12", 0, False), ("2026-11", 0, False)],
)
@pytest.mark.parametrize("include_ui", [False, True])
def test_github_months_respect_canonical_observation_month(realistic_core, tmp_path, month, commits, rejected, include_ui):
    name = "datos/latest/github_commits_frameworks_monthly.csv"
    data = f"framework,month,commits\nReact,{month},{commits}\n".encode()
    root, context, hashes = replace_commit_datasets(
        realistic_core, f"React,{commits}\n".encode(), f"React,{month},{commits}\n".encode())
    target = tmp_path.parent / (tmp_path.name + "-github-month")
    if rejected:
        with pytest.raises(ValueError, match="Future monthly data: github_commits_frameworks_monthly"):
            build_core_recovery_bundle(root, target, summaries=context["canonical_summaries"],
                expected_sha256=hashes, clock=context["clock"], include_ui=include_ui)
        assert not (target / "frontend/assets/data/run_manifest.json").exists()
    else:
        build_core_recovery_bundle(root, target, summaries=context["canonical_summaries"],
            expected_sha256=hashes, clock=context["clock"], include_ui=include_ui)
        manifest = json.loads((target / "frontend/assets/data/run_manifest.json").read_bytes())
        assert validate_public_run_manifest(manifest) == (True, [])
        if include_ui:
            bridge = json.loads((target / "frontend/assets/data/github_frameworks_history.json").read_bytes())
            assert any(point == {"month": month, "commits": commits}
                       for series in bridge["series"] for point in series["points"])
        assert (target / name).read_bytes() == data
    assert (root / name).read_bytes() == data


def test_ui_assets_from_realistic_core_without_history(realistic_core, tmp_path, monkeypatch, api):
    root, context, hashes, samples = realistic_core
    target = tmp_path.parent / (tmp_path.name + "-ui")
    build_core_recovery_bundle(root, target, summaries=context["canonical_summaries"],
                               expected_sha256=hashes, clock=context["clock"], include_ui=True)
    assets = target / "frontend/assets/data"
    payload = json.loads((assets / "run_manifest.json").read_bytes())
    assert validate_public_run_manifest(payload) == (True, [])
    assert payload["community_status"] == "unavailable"
    assert payload["trend_score_status"] == "blocked_recovery"
    assert json.loads((assets / "so_volumen_history.json").read_bytes())["source_mode"] == "latest"
    assert json.loads((assets / "github_frameworks_history.json").read_bytes())["has_historical_comparison"] is False
    summary_times = {s["dataset"]: s["updated_at_utc"] for s in context["canonical_summaries"]}
    assert json.loads((assets / "github_lenguajes_public.json").read_bytes())["source_updated_at_utc"] == summary_times["github_lenguajes"]
    assert json.loads((assets / "so_volumen_history.json").read_bytes())["latest_snapshot_date"] == summary_times["so_volumen_preguntas"][:10]
    assert json.loads((assets / "github_lenguajes_public.json").read_bytes())["languages"][0]["repos_count"] == 1
    assert json.loads((assets / "github_frameworks_history.json").read_bytes())["latest_frameworks"][0]["commits_2025"] == 42
    assert json.loads((assets / "github_correlacion_history.json").read_bytes())["latest_items"][0]["stars"] == 100
    assert json.loads((assets / "so_volumen_history.json").read_bytes())["latest_items"][0]["preguntas"] == 12
    assert json.loads((assets / "so_aceptacion_history.json").read_bytes())["latest_items"][0]["respuestas_aceptadas"] == 6
    assert json.loads((assets / "so_tendencias_history.json").read_bytes())["series"][0]["points"][0] == 12
    assert not list(assets.glob("*reddit*"))
    assert not list(assets.glob("*trend_score*"))
    trend_name = "datos/latest/so_tendencias_mensuales.csv"
    trend_summary = next(s for s in context["canonical_summaries"] if s["dataset"] == "so_tendencias_mensuales")
    for label, rows, expected_months, has_drop in (
        ("observed-zero", b"2026-11,12\n2026-12,0\n", ["2026-11", "2026-12"], True),
        ("future-placeholder", b"2026-12,12\n2027-01,0\n", ["2026-12"], False),
    ):
        data = b"mes,Python\n" + rows
        (root / trend_name).write_bytes(data)
        hashes[trend_name] = hashlib.sha256(data).hexdigest()
        trend_summary["row_count"] = 2
        observed_target = tmp_path.parent / (tmp_path.name + label)
        build_core_recovery_bundle(root, observed_target, summaries=context["canonical_summaries"],
            expected_sha256=hashes, clock=context["clock"], include_ui=True)
        public = observed_target / "frontend/assets/data"
        trends = json.loads((public / "so_tendencias_history.json").read_bytes())
        assert trends["months"] == expected_months
        assert bool(trends["summary"]["largest_relative_drop"]) is has_drop
        assert "2027-01" not in (public / "so_tendencias_mensuales.csv").read_text()
        assert trends["series"][0]["has_relative_comparison"] is has_drop
        assert (observed_target / trend_name).read_bytes() == data
    trend_summary["row_count"] = 1
    (root / trend_name).write_bytes(samples["so_tendencias_mensuales"])
    hashes[trend_name] = hashlib.sha256(samples["so_tendencias_mensuales"]).hexdigest()
    for dataset, replacement in (
        ("so_tendencias_mensuales", b"mes,Python\n2099-01,12\n"),
        ("github_commits_frameworks_monthly", b"framework,month,commits\nReact,2099-01,42\n"),
    ):
        name = f"datos/latest/{dataset}.csv"
        (root / name).write_bytes(replacement)
        hashes[name] = hashlib.sha256(replacement).hexdigest()
        with pytest.raises(ValueError, match="Future monthly data"):
            build_core_recovery_bundle(root, tmp_path.parent / (tmp_path.name + "-future-" + dataset),
                summaries=context["canonical_summaries"], expected_sha256=hashes,
                clock=context["clock"], include_ui=True)
        (root / name).write_bytes(samples[dataset])
        hashes[name] = hashlib.sha256(samples[dataset]).hexdigest()
    name = "datos/latest/so_tendencias_mensuales.csv"
    placeholder = b"mes,Python\n2027-01,0\n"
    (root / name).write_bytes(placeholder)
    hashes[name] = hashlib.sha256(placeholder).hexdigest()
    placeholder_target = tmp_path.parent / (tmp_path.name + "-future-placeholder")
    build_core_recovery_bundle(root, placeholder_target,
        summaries=context["canonical_summaries"], expected_sha256=hashes,
        clock=context["clock"], include_ui=True)
    placeholder_public = placeholder_target / "frontend/assets/data"
    placeholder_trends = json.loads((placeholder_public / "so_tendencias_history.json").read_bytes())
    assert placeholder_trends["months"] == []
    assert placeholder_trends["summary"]["best_retention"] is None
    assert placeholder_trends["summary"]["current_leader"] is None
    assert "2027-01" not in (placeholder_public / "so_tendencias_mensuales.csv").read_text()
    (root / name).write_bytes(samples["so_tendencias_mensuales"])
    hashes[name] = hashlib.sha256(samples["so_tendencias_mensuales"]).hexdigest()
    trusted_files = {name: (target / name).read_bytes() for name in CORE_UI_PATHS}
    inventory = {name: {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                 for name, data in trusted_files.items()}
    def package(files):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            for name, data in sorted(files.items()):
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | 0o644) << 16
                archive.writestr(entry, data)
        return stream.getvalue()
    archive = package(trusted_files)
    digest = hashlib.sha256(archive).hexdigest()
    def verify(at, summaries=context["canonical_summaries"]):
        verify_weekly_bundle_content(archive, trusted_archive_sha256=digest,
                                     trusted_inventory=inventory, trusted_summaries=summaries,
                                     clock=lambda: at)
    verify(context["clock"]())
    api["run"]["created_at"] = "2026-12-13T23:00:00Z"
    api["artifacts"][3]["digest"] = "sha256:" + digest
    api["jobs"][2]["conclusion"] = "skipped"
    api["artifacts"] = [item for item in api["artifacts"] if not item["name"].startswith("reddit-data-")]
    attempt = dict(api["run"], run_started_at="2026-12-13T23:30:00Z")
    def transport(path):
        if path.endswith("/attempts/1"):
            return 200, json.dumps(attempt), {}
        return api["transport"](path)
    checked = check_weekly_recovery_bundle(
        transport, EXPECTED, artifact_id=104, archive=archive,
        trusted_inventory=inventory, trusted_summaries=context["canonical_summaries"],
        window_start_utc="2026-12-13T23:00:00Z", window_end_utc="2026-12-15T00:00:00Z",
        clock=context["clock"],
    )
    assert checked.artifacts[0][1] == 104
    api["run"].update(status="completed", conclusion="success")
    attempt.update(status="completed", conclusion="success")
    deployed = check_weekly_recovery_bundle(
        transport, EXPECTED, artifact_id=104, archive=archive, phase="deploy",
        trusted_inventory=inventory, trusted_summaries=context["canonical_summaries"],
        window_start_utc="2026-12-13T23:00:00Z", window_end_utc="2026-12-15T00:00:00Z",
        clock=context["clock"],
    )
    assert deployed.state == ("completed", "success")
    earliest_deploy = min(datetime.fromisoformat(s["updated_at_utc"])
                          for s in context["canonical_summaries"])
    with pytest.raises(ValueError, match="stale"):
        check_weekly_recovery_bundle(
            transport, EXPECTED, artifact_id=104, archive=archive, phase="deploy",
            trusted_inventory=inventory, trusted_summaries=context["canonical_summaries"],
            window_start_utc="2026-12-13T23:00:00Z", window_end_utc="2026-12-15T00:00:00Z",
            clock=lambda: earliest_deploy + timedelta(hours=192, seconds=1),
        )
    api["run"].update(status="in_progress", conclusion=None)
    attempt.update(status="in_progress", conclusion=None)
    attempt["run_started_at"] = "2026-12-14T01:00:00Z"
    with pytest.raises(ValueError, match="outside the producer attempt window"):
        check_weekly_recovery_bundle(
            transport, EXPECTED, artifact_id=104, archive=archive,
            trusted_inventory=inventory, trusted_summaries=context["canonical_summaries"],
            window_start_utc="2026-12-13T23:00:00Z", window_end_utc="2026-12-15T00:00:00Z",
            clock=context["clock"],
        )
    earliest = min(parse for parse in (datetime.fromisoformat(s["updated_at_utc"])
                                        for s in context["canonical_summaries"]))
    attempt["run_started_at"] = "2026-12-13T23:30:00Z"
    observed_times = iter([earliest + timedelta(hours=192),
                           earliest + timedelta(hours=192, seconds=1)])
    with pytest.raises(ValueError, match="stale"):
        check_weekly_recovery_bundle(
            transport, EXPECTED, artifact_id=104, archive=archive,
            trusted_inventory=inventory, trusted_summaries=context["canonical_summaries"],
            window_start_utc="2026-12-13T23:00:00Z", window_end_utc="2026-12-15T00:00:00Z",
            clock=lambda: next(observed_times),
        )
    run_reads = 0
    def changing_transport(path):
        nonlocal run_reads
        if path.endswith("/actions/runs/30"):
            run_reads += 1
            if run_reads == 7:
                api["run"]["head_sha"] = "c" * 40
        return transport(path)
    with pytest.raises(ValueError, match="Run drift"):
        check_weekly_recovery_bundle(
            changing_transport, EXPECTED, artifact_id=104, archive=archive,
            trusted_inventory=inventory, trusted_summaries=context["canonical_summaries"],
            window_start_utc="2026-12-13T23:00:00Z", window_end_utc="2026-12-15T00:00:00Z",
            clock=context["clock"],
        )
    api["run"]["head_sha"] = EXPECTED.sha
    verify(earliest + timedelta(hours=192))
    with pytest.raises(ValueError, match="stale"):
        verify(earliest + timedelta(hours=192, seconds=1))
    altered = [dict(s) for s in context["canonical_summaries"]]
    altered[0]["row_count"] += 1
    with pytest.raises(ValueError, match="trusted summaries"):
        verify(context["clock"](), altered)
    bridge_name = "frontend/assets/data/so_tendencias_history.json"
    changed = dict(trusted_files)
    assert b"Python" in changed[bridge_name]
    changed[bridge_name] = changed[bridge_name].replace(b"Python", b"Pythoo", 1)
    changed_archive = package(changed)
    changed_inventory = dict(inventory)
    changed_inventory[bridge_name] = {"size": len(changed[bridge_name]),
                                      "sha256": hashlib.sha256(changed[bridge_name]).hexdigest()}
    with pytest.raises(ValueError, match="reconstructed content"):
        verify_weekly_bundle_content(changed_archive,
            trusted_archive_sha256=hashlib.sha256(changed_archive).hexdigest(),
            trusted_inventory=changed_inventory, trusted_summaries=context["canonical_summaries"],
            clock=context["clock"])
    manifest_name = "frontend/assets/data/run_manifest.json"
    changed = dict(trusted_files)
    changed[manifest_name] = changed[manifest_name].replace(b"pass_with_warnings", b"pass")
    changed_archive = package(changed)
    changed_inventory = dict(inventory)
    changed_inventory[manifest_name] = {"size": len(changed[manifest_name]),
                                        "sha256": hashlib.sha256(changed[manifest_name]).hexdigest()}
    with pytest.raises(ValueError, match="invalid recovery manifest"):
        verify_weekly_bundle_content(changed_archive,
            trusted_archive_sha256=hashlib.sha256(changed_archive).hexdigest(),
            trusted_inventory=changed_inventory, trusted_summaries=context["canonical_summaries"],
            clock=context["clock"])
    historical_proof, frozen = make_historical_fixture(root)
    historic_target = tmp_path.parent / (tmp_path.name + "-historical")
    build_core_recovery_bundle(root, historic_target, summaries=context["canonical_summaries"],
        expected_sha256=hashes, clock=context["clock"], include_ui=True,
        historical_root=root, historical_archive=historical_proof)
    history_manifest = json.loads((historic_target / manifest_name).read_bytes())
    assert history_manifest["community_status"] == "historical"
    assert history_manifest["available_sources"] == ["github", "stackoverflow"]
    assert {item["updated_at_utc"] for item in history_manifest["historical_datasets"]} == {"2026-11-16T03:00:00Z"}
    assert history_manifest["trend_score_status"] == "blocked_recovery"
    historical_files = {name: (historic_target / name).read_bytes() for name in CORE_UI_PATHS | HISTORICAL_PATHS}
    historical_inventory = {name: {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                            for name, data in historical_files.items()}
    historical_zip = package(historical_files)
    api["artifacts"][-1]["digest"] = "sha256:" + hashlib.sha256(historical_zip).hexdigest()
    check_weekly_recovery_bundle(
        transport, EXPECTED, artifact_id=104, archive=historical_zip,
        trusted_inventory=historical_inventory, trusted_summaries=context["canonical_summaries"],
        window_start_utc="2026-12-13T23:00:00Z", window_end_utc="2026-12-15T00:00:00Z",
        clock=context["clock"], trusted_historical_archive=historical_proof,
    )
    incomplete_proof = {"git_commit": historical_proof["git_commit"],
                        "sha256": dict(historical_proof["sha256"])}
    intersection = "frontend/assets/data/reddit_interseccion_history.json"
    del incomplete_proof["sha256"][intersection]
    api["run"].update(status="completed", conclusion="success")
    attempt.update(status="completed", conclusion="success")
    historical_deploy = check_weekly_recovery_bundle(
        transport, EXPECTED, artifact_id=104, archive=historical_zip, phase="deploy",
        trusted_inventory=historical_inventory, trusted_summaries=context["canonical_summaries"],
        window_start_utc="2026-12-13T23:00:00Z", window_end_utc="2026-12-15T00:00:00Z",
        clock=context["clock"], trusted_historical_archive=historical_proof,
    )
    assert historical_deploy.state == ("completed", "success")
    with pytest.raises(ValueError, match="historical archive identity"):
        check_weekly_recovery_bundle(
            transport, EXPECTED, artifact_id=104, archive=historical_zip, phase="deploy",
            trusted_inventory=historical_inventory, trusted_summaries=context["canonical_summaries"],
            window_start_utc="2026-12-13T23:00:00Z", window_end_utc="2026-12-15T00:00:00Z",
            clock=context["clock"], trusted_historical_archive=incomplete_proof,
        )
    api["run"].update(status="in_progress", conclusion=None)
    attempt.update(status="in_progress", conclusion=None)
    with pytest.raises(ValueError, match="historical archive identity"):
        verify_weekly_bundle_content(historical_zip,
            trusted_archive_sha256=hashlib.sha256(historical_zip).hexdigest(),
            trusted_inventory=historical_inventory, trusted_summaries=context["canonical_summaries"],
            clock=context["clock"], trusted_historical_archive=incomplete_proof)
    with pytest.raises(ValueError, match="allowlist"):
        verify_weekly_bundle_content(historical_zip,
            trusted_archive_sha256=hashlib.sha256(historical_zip).hexdigest(),
            trusted_inventory=historical_inventory, trusted_summaries=context["canonical_summaries"],
            clock=context["clock"])
    original = frozen[root / intersection]
    (root / intersection).write_bytes(original + b" ")
    with pytest.raises(ValueError, match="Archive identity mismatch"):
        build_core_recovery_bundle(root, tmp_path.parent / (tmp_path.name + "-bad-history"),
            summaries=context["canonical_summaries"], expected_sha256=hashes,
            clock=context["clock"], include_ui=True, historical_root=root, historical_archive=historical_proof)
    (root / intersection).write_bytes(original)
    receipt_path = "datos/source_packages/reddit/receipt.json"
    receipt = frozen[root / receipt_path]
    bad_receipt = receipt.replace(b'"source_date_utc": "2026-11-16"',
                                  b'"source_date_utc": "2026-11-17"')
    assert bad_receipt != receipt
    (root / receipt_path).write_bytes(bad_receipt)
    corrupt_proof = {"git_commit": historical_proof["git_commit"],
                     "sha256": dict(historical_proof["sha256"])}
    corrupt_proof["sha256"][receipt_path] = hashlib.sha256(bad_receipt).hexdigest()
    with pytest.raises(ValueError, match="Invalid Reddit source package"):
        build_core_recovery_bundle(root, tmp_path.parent / (tmp_path.name + "-bad-receipt"),
            summaries=context["canonical_summaries"], expected_sha256=hashes,
            clock=context["clock"], include_ui=True, historical_root=root, historical_archive=corrupt_proof)
    (root / receipt_path).write_bytes(receipt)
    for filename in ("reddit_sentimiento_frameworks.csv", "reddit_temas_emergentes.csv"):
        name = "datos/" + filename
        original_csv = frozen[root / name]
        changed_csv = original_csv.replace(b"Python", b"Pythoo", 1)
        assert changed_csv != original_csv
        (root / name).write_bytes(changed_csv)
        corrupt_proof = {"git_commit": historical_proof["git_commit"],
                         "sha256": dict(historical_proof["sha256"])}
        corrupt_proof["sha256"][name] = hashlib.sha256(changed_csv).hexdigest()
        with pytest.raises(ValueError, match="Invalid Reddit source package"):
            build_core_recovery_bundle(root, tmp_path.parent / (tmp_path.name + "-bad-" + filename),
                summaries=context["canonical_summaries"], expected_sha256=hashes,
                clock=context["clock"], include_ui=True, historical_root=root, historical_archive=corrupt_proof)
        (root / name).write_bytes(original_csv)
    again = tmp_path.parent / (tmp_path.name + "-ui-again")
    build_core_recovery_bundle(root, again, summaries=context["canonical_summaries"],
                               expected_sha256=hashes, clock=context["clock"], include_ui=True)
    assert {p.relative_to(target).as_posix(): p.read_bytes() for p in target.rglob("*") if p.is_file()} == {
        p.relative_to(again).as_posix(): p.read_bytes() for p in again.rglob("*") if p.is_file()
    }
    corrupt = b"mes,Python\n2026-01,not-a-number\n"
    path = "datos/latest/so_tendencias_mensuales.csv"
    (root / path).write_bytes(corrupt)
    hashes[path] = hashlib.sha256(corrupt).hexdigest()
    with pytest.raises(ValueError):
        build_core_recovery_bundle(root, tmp_path.parent / (tmp_path.name + "-bad-ui"),
                                   summaries=context["canonical_summaries"], expected_sha256=hashes,
                                   clock=context["clock"], include_ui=True)
    (root / path).write_bytes(samples["so_tendencias_mensuales"])
    hashes[path] = hashlib.sha256(samples["so_tendencias_mensuales"]).hexdigest()
    for i, (dataset, data) in enumerate((
        ("so_tasa_aceptacion", b"tecnologia,total_preguntas,respuestas_aceptadas,tasa_aceptacion_pct\nPython,12,13,50\n"),
        ("github_lenguajes", b"lenguaje,repos_count,porcentaje\n,10,50\n"),
        ("github_lenguajes", b"lenguaje,repos_count,porcentaje\nPython,1,0\n"),
        ("so_volumen_preguntas", b"lenguaje,preguntas_nuevas_2025\nPython,12.5\n"),
        ("github_ai_repos_insights", b"value\n1\n"),
        ("github_ai_repos_insights", b"total_repos_analizados,repos_ai_detectados,porcentaje_ai,mes_pico_ai,repos_mes_pico_ai,top_keywords_ai,top_repos_ai\nwrong,1,100,2025-01,1,ai,example\n"),
        ("github_ai_repos_insights", b"total_repos_analizados,repos_ai_detectados,porcentaje_ai,mes_pico_ai,repos_mes_pico_ai,top_keywords_ai,top_repos_ai\n10,1,10,2025-01,1,ai,example\n"),
        ("github_ai_repos_insights", b"total_repos_analizados,repos_ai_detectados,porcentaje_ai,mes_pico_ai,repos_mes_pico_ai,top_keywords_ai,top_repos_ai\n1,1,5,2025-01,1,ai,example\n"),
        ("github_commits_frameworks_monthly", b"framework,month,commits\nReact,2026-01,42\n React ,2026-01,8\n"),
        ("so_tendencias_mensuales", b"mes,Python\nnot-a-month,12\n"),
        ("so_tendencias_mensuales", b"mes,Python\n2026-01,12\n2026-01,8\n"),
    )):
        path = f"datos/latest/{dataset}.csv"
        (root / path).write_bytes(data)
        hashes[path] = hashlib.sha256(data).hexdigest()
        summary = next(s for s in context["canonical_summaries"] if s["dataset"] == dataset)
        if data.count(b"\n") == 3:
            summary["row_count"] = 2
        message = ("Duplicate GitHub framework month" if dataset == "github_commits_frameworks_monthly"
                   else "Invalid Stack Overflow months") if data.count(b"\n") == 3 else None
        with pytest.raises(ValueError, match=message):
            build_core_recovery_bundle(root, tmp_path.parent / (tmp_path.name + f"-bad-{i}"),
                                       summaries=context["canonical_summaries"], expected_sha256=hashes,
                                       clock=context["clock"], include_ui=True)
        summary["row_count"] = 1
        (root / path).write_bytes(samples[dataset])
        hashes[path] = hashlib.sha256(samples[dataset]).hexdigest()
    exporter = core_recovery_bundle.export_recovery_assets

    def mutate_bridge(destination, summaries, generated_at):
        encoded = exporter(destination, summaries, generated_at)
        (destination / "frontend/assets/data/so_volumen_history.json").write_bytes(b"{}")
        return encoded

    monkeypatch.setattr(core_recovery_bundle, "export_recovery_assets", mutate_bridge)
    with pytest.raises(ValueError, match="JSON identity mismatch"):
        build_core_recovery_bundle(root, tmp_path.parent / (tmp_path.name + "-bad-json"),
                                   summaries=context["canonical_summaries"], expected_sha256=hashes,
                                   clock=context["clock"], include_ui=True)


def replace_commit_datasets(realistic_core, totals, monthly):
    root, context, hashes, _ = realistic_core
    for dataset, data in (("github_commits_frameworks", b"framework,commits_2025\n" + totals),
                          ("github_commits_frameworks_monthly", b"framework,month,commits\n" + monthly)):
        path = "datos/latest/" + dataset + ".csv"
        (root / path).write_bytes(data)
        hashes[path] = hashlib.sha256(data).hexdigest()
        summary = next(s for s in context["canonical_summaries"] if s["dataset"] == dataset)
        summary["row_count"] = data.count(b"\n") - 1
    return root, context, hashes


@pytest.mark.parametrize(("totals", "monthly"), [
    (b"React,42\n", b"React,2026-01,41\n"),
    (b"React,42\n", b"React,2026-01,42\nReact,2026-02,1\n"),
    (b"React,42\nVue,0\n", b"React,2026-01,42\n"),
    (b"React,42\n", b"React,2026-01,42\nVue,2026-01,0\n"),
    (b"React,42\nVue,8\n", b"React,2026-01,8\nVue,2026-01,42\n"),
    (b"React,7\nReact,42\n", b"React,2026-01,42\n"),
])
def test_recovery_rejects_a_series_that_contradicts_the_commit_totals(realistic_core, tmp_path, totals, monthly):
    root, context, hashes = replace_commit_datasets(realistic_core, totals, monthly)
    target = tmp_path.parent / (tmp_path.name + "-bundle")
    with pytest.raises(ValueError, match="GitHub monthly commits differ from the framework totals"):
        build_core_recovery_bundle(root, target, summaries=context["canonical_summaries"],
                                   expected_sha256=hashes, clock=context["clock"], include_ui=True)
    assert not (target / "frontend/assets/data/github_frameworks_history.json").exists()


def test_recovery_accepts_quiet_months_and_frameworks_that_add_up(realistic_core, tmp_path):
    root, context, hashes = replace_commit_datasets(
        realistic_core, b"React,42\nVue,0\n", b"React,2026-01,40\nReact,2026-02,2\nVue,2026-01,0\n")
    target = tmp_path.parent / (tmp_path.name + "-bundle")
    build_core_recovery_bundle(root, target, summaries=context["canonical_summaries"],
                               expected_sha256=hashes, clock=context["clock"], include_ui=True)
    assert (target / "frontend/assets/data/github_frameworks_history.json").exists()
