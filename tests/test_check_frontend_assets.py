import builtins
import json
import shutil
from pathlib import Path

import pytest

from quality.core_recovery_bundle import build_core_recovery_bundle
from tests.test_community_recovery_manifest import archive as historical_fixture

from scripts.check_frontend_assets import ASSET_ALLOWLIST, _recovery_assets, run_policy_check

pytest_plugins = ["tests.test_core_recovery_bundle"]


def _write_frontend_reference_file(frontend_lib_dir: Path, asset_names: set[str]) -> None:
    frontend_lib_dir.mkdir(parents=True, exist_ok=True)
    lines = [f"final _a{i} = 'assets/data/{name}';" for i, name in enumerate(sorted(asset_names), start=1)]
    (frontend_lib_dir / "asset_refs.dart").write_text("\n".join(lines), encoding="utf-8")


def test_assets_policy_warning_mode_does_not_fail(tmp_path):
    root = tmp_path
    assets_dir = root / "frontend" / "assets" / "data"
    lib_dir = root / "frontend" / "lib"

    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "trend_score.csv").write_text("score\n1\n", encoding="utf-8")
    _write_frontend_reference_file(lib_dir, {"trend_score.csv"})

    result = run_policy_check(
        root=root,
        mode="warning",
        max_file_kb=150,
        max_total_kb=600,
        max_critical_kb=250,
    )

    assert result == 0


def test_assets_policy_strict_mode_fails_on_missing_required(tmp_path):
    root = tmp_path
    assets_dir = root / "frontend" / "assets" / "data"
    lib_dir = root / "frontend" / "lib"

    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "trend_score.csv").write_text("score\n1\n", encoding="utf-8")
    _write_frontend_reference_file(lib_dir, {"trend_score.csv"})

    result = run_policy_check(
        root=root,
        mode="strict",
        max_file_kb=150,
        max_total_kb=600,
        max_critical_kb=250,
    )

    assert result == 1


def test_assets_policy_strict_mode_passes_when_contract_is_met(tmp_path):
    root = tmp_path
    assets_dir = root / "frontend" / "assets" / "data"
    lib_dir = root / "frontend" / "lib"

    assets_dir.mkdir(parents=True, exist_ok=True)
    for asset_name in ASSET_ALLOWLIST:
        (assets_dir / asset_name).write_text("ok\n", encoding="utf-8")

    _write_frontend_reference_file(lib_dir, ASSET_ALLOWLIST)

    result = run_policy_check(
        root=root,
        mode="strict",
        max_file_kb=150,
        max_total_kb=600,
        max_critical_kb=250,
    )

    assert result == 0


@pytest.fixture
def recovery_assets(realistic_core, tmp_path):
    source, context, hashes, _ = realistic_core
    destination = tmp_path.parent / (tmp_path.name + "-policy-recovery")
    build_core_recovery_bundle(source, destination, summaries=context["canonical_summaries"],
                               expected_sha256=hashes, clock=context["clock"], include_ui=True)
    _write_frontend_reference_file(destination / "frontend/lib", ASSET_ALLOWLIST)
    return destination


def _strict(root, **limits):
    return run_policy_check(root=root, mode="strict", max_file_kb=limits.get("file", 150),
                            max_total_kb=limits.get("total", 600), max_critical_kb=limits.get("critical", 250))


def test_valid_recovery_without_reddit_passes_strict_assets_policy(recovery_assets):
    assert _strict(recovery_assets) == 0
    from quality.weekly_artifact_integrity import CORE_UI_PATHS
    names = {p.removeprefix("frontend/assets/data/") for p in CORE_UI_PATHS
             if p.startswith("frontend/assets/data/")}
    assert _recovery_assets(recovery_assets / "frontend/assets/data/run_manifest.json") == (names, [])


def test_recovery_policy_does_not_import_data_processing_dependencies(recovery_assets, monkeypatch):
    original_import = builtins.__import__
    def guarded_import(name, *args, **kwargs):
        if name in {"pandas", "export_history_json", "quality.weekly_artifact_integrity"}:
            raise AssertionError("Frontend asset policy imported backend data processing")
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded_import)
    assert _strict(recovery_assets) == 0


def test_recovery_assets_pass_policy_against_real_flutter_references(realistic_core, tmp_path):
    source, context, hashes, _ = realistic_core
    destination = tmp_path.parent / (tmp_path.name + "-policy-real-frontend")
    build_core_recovery_bundle(source, destination, summaries=context["canonical_summaries"],
                               expected_sha256=hashes, clock=context["clock"], include_ui=True)
    flutter_lib = Path(__file__).resolve().parents[1] / "frontend/lib"
    shutil.copytree(flutter_lib, destination / "frontend/lib")
    assert _strict(destination) == 0


@pytest.mark.parametrize("defect", ["stale_score", "stale_reddit", "unexpected", "missing", "invalid_manifest",
                                    "duplicate_manifest", "file_budget", "total_budget", "critical_budget"])
def test_recovery_assets_policy_fails_closed(recovery_assets, defect):
    assets = recovery_assets / "frontend/assets/data"
    manifest = assets / "run_manifest.json"
    if defect == "stale_score":
        (assets / "trend_score.csv").write_text("stale")
    elif defect == "stale_reddit":
        (assets / "reddit_sentimiento_public.json").write_text("stale")
    elif defect == "unexpected":
        (assets / "unexpected.json").write_text("{}")
    elif defect == "missing":
        (assets / "github_lenguajes.csv").unlink()
    elif defect == "invalid_manifest":
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["community_status"] = "historical"
        manifest.write_text(json.dumps(data), encoding="utf-8")
    elif defect == "duplicate_manifest":
        text = manifest.read_text(encoding="utf-8")
        manifest.write_text(text.replace('"manifest_version":', '"manifest_version": "1.1.0", "manifest_version":', 1),
                            encoding="utf-8")
    elif defect == "file_budget":
        assert _strict(recovery_assets, file=0) == 1
        return
    elif defect == "total_budget":
        assert _strict(recovery_assets, total=0) == 1
        return
    else:
        assert _strict(recovery_assets, critical=0) == 1
        return
    assert _strict(recovery_assets) == 1


def test_accredited_historical_recovery_passes_strict_assets_policy(realistic_core, tmp_path):
    source, context, hashes, _ = realistic_core
    historical = tmp_path / "historical"
    historical.mkdir()
    proof, _ = historical_fixture(historical)
    destination = tmp_path.parent / (tmp_path.name + "-policy-historical")
    build_core_recovery_bundle(source, destination, summaries=context["canonical_summaries"],
        expected_sha256=hashes, clock=context["clock"], include_ui=True,
        historical_root=historical, historical_archive=proof)
    _write_frontend_reference_file(destination / "frontend/lib", ASSET_ALLOWLIST)
    assert _strict(destination) == 0
    from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS
    names = {p.removeprefix("frontend/assets/data/") for p in CORE_UI_PATHS | HISTORICAL_PATHS
             if p.startswith("frontend/assets/data/")}
    assert _recovery_assets(destination / "frontend/assets/data/run_manifest.json") == (names, [])
