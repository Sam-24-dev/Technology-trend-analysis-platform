"""Exercise Pages verification using generated assets and synthetic transport."""

import hashlib
from datetime import timedelta

import pytest
from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS

from scripts.build_admitted_weekly_bundle import build_admitted_weekly_bundle
from scripts.check_published_recovery import ROOTS, check_published_recovery
from tests.test_community_recovery_manifest import archive as make_historical_fixture
from tests.test_etl_run_admission import EXPECTED

pytest_plugins = ["tests.test_build_admitted_weekly_bundle"]


@pytest.fixture
def deployed(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    output = tmp_path / "bundle"
    build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
        source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"])
    contents = {name: (output / name).read_bytes() for name in CORE_UI_PATHS}
    inventory = {name: {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                 for name, data in contents.items()}
    public = {}
    for name, data in contents.items():
        if name.startswith("frontend/assets/data/"):
            for root in ROOTS:
                public[root + name.removeprefix("frontend/assets/data/")] = data
    def transport(path):
        assert any(path.startswith(root) for root in ROOTS)
        return (200, public[path]) if path in public else (404, b"")
    return context, inventory, public, transport


def test_both_asset_roots_serve_admitted_bundle_without_reddit(deployed):
    context, inventory, _, transport = deployed
    manifest = check_published_recovery(transport, trusted_inventory=inventory, clock=context["clock"])
    assert manifest["community_status"] == "unavailable"
    assert manifest["trend_score_status"] == "blocked_recovery"


@pytest.mark.parametrize("damage", ["manifest", "asset", "missing", "stale_reddit", "stale_score"])
def test_stale_or_incompatible_published_data_is_rejected(deployed, damage):
    context, inventory, public, transport = deployed
    if damage == "manifest":
        public[ROOTS[0] + "run_manifest.json"] = b"{}"
    elif damage == "asset":
        public[ROOTS[1] + "github_frameworks_history.json"] = b"modified"
    elif damage == "missing":
        del public[ROOTS[1] + "so_volumen_history.json"]
    elif damage == "stale_reddit":
        public[ROOTS[0] + "reddit_temas_history.json"] = b"old"
    else:
        public[ROOTS[1] + "trend_score_history.json"] = b"old"
    with pytest.raises(ValueError):
        check_published_recovery(transport, trusted_inventory=inventory, clock=context["clock"])


def test_expired_published_bundle_is_not_reported_as_recovered(deployed):
    context, inventory, _, transport = deployed
    now = context["clock"]()
    with pytest.raises(ValueError, match="stale"):
        check_published_recovery(transport, trusted_inventory=inventory,
                                 clock=lambda: now + timedelta(hours=193))


@pytest.mark.parametrize("stale_root", [None, *ROOTS])
def test_historical_only_allows_the_independently_admitted_bridges(source_snapshot, api, tmp_path, stale_root):
    context, artifacts, evidence = source_snapshot
    historical = tmp_path / "historical"
    historical.mkdir()
    proof, _ = make_historical_fixture(historical)
    output = tmp_path / "bundle"
    build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
        source_evidence=evidence, destination=output, output_root=tmp_path, clock=context["clock"],
        historical_root=historical, historical_archive=proof)
    contents = {name: (output / name).read_bytes() for name in CORE_UI_PATHS | HISTORICAL_PATHS}
    inventory = {name: {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                 for name, data in contents.items()}
    public = {root + name.removeprefix("frontend/assets/data/"): data
              for name, data in contents.items() if name.startswith("frontend/assets/data/") for root in ROOTS}
    if stale_root:
        public[stale_root + "interseccion_github_reddit.csv"] = b"stale"
    def transport(path):
        return (200, public[path]) if path in public else (404, b"")
    if stale_root:
        with pytest.raises(ValueError, match="Incompatible asset"):
            check_published_recovery(transport, trusted_inventory=inventory, clock=context["clock"])
    else:
        result = check_published_recovery(transport, trusted_inventory=inventory, clock=context["clock"])
        assert result["community_status"] == "historical"
