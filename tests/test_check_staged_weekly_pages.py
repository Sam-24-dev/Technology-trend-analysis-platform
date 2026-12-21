"""Validate the actual staged build output with synthetic recovery assets."""

import hashlib
import io
import json
import zipfile

import pytest

from scripts import check_staged_weekly_pages as runner

pytest_plugins = ["tests.test_run_weekly_publish"]


@pytest.fixture
def staged(active_run, tmp_path, monkeypatch):
    return _stage(active_run, tmp_path, monkeypatch)


@pytest.fixture
def staged_historical(active_historical, tmp_path, monkeypatch):
    return _stage(active_historical, tmp_path, monkeypatch)


def _stage(active, tmp_path, monkeypatch):
    reader, _, _, context = active
    root = tmp_path / "project"
    build = root / "frontend/build/web"
    archive = reader.artifacts[104]
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        inventory = {name: {"size": len(bundle.read(name)), "sha256": hashlib.sha256(bundle.read(name)).hexdigest()}
                     for name in bundle.namelist()}
        for prefix in ("assets/data/", "assets/assets/data/"):
            for name in bundle.namelist():
                if name.startswith("frontend/assets/data/"):
                    path = build / prefix / name.removeprefix("frontend/assets/data/")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(bundle.read(name))
    monkeypatch.setattr(runner, "ROOT", root)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("TTAP_ADMITTED_INVENTORY", json.dumps(inventory))
    check = runner.check_published_recovery
    monkeypatch.setattr(runner, "check_published_recovery",
                        lambda *args, **kwargs: check(*args, clock=context["clock"], **kwargs))
    return build


def test_both_staged_asset_roots_match_admitted_inventory(staged):
    assert runner.main()["community_status"] == "unavailable"


def test_both_staged_asset_roots_match_admitted_historical_inventory(staged_historical):
    assert runner.main()["community_status"] == "historical"


@pytest.mark.parametrize("defect", ["missing_csv", "wrong_json", "stale_score", "stale_reddit"])
def test_incomplete_or_stale_build_is_rejected_before_deploy(staged, defect):
    root = staged / "assets/data"
    if defect == "missing_csv":
        (root / "github_lenguajes.csv").unlink()
    elif defect == "wrong_json":
        (root / "run_manifest.json").write_text("{}")
    elif defect == "stale_score":
        (root / "trend_score.csv").write_text("stale")
    else:
        (root / "reddit_sentimiento_public.json").write_text("{}")
    with pytest.raises(ValueError):
        runner.main()
