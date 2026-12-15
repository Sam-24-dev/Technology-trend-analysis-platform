from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from generate_run_manifest import generate_manifest_from_final_bridges, generate_manifest_public
from quality.source_freshness import REQUIRED_SOURCE_DATASETS


BACKEND_ONLY_CHECK = """import json, sys
sys.path.insert(0, sys.argv[1])
from config.run_manifest_public_contract import validate_public_run_manifest
assert 'scripts' not in sys.modules
payload = json.load(sys.stdin)
print(json.dumps(validate_public_run_manifest(payload)))
if payload['manifest_version'] == '1.0.0':
    assert 'quality.community_recovery' not in sys.modules
assert 'scripts' not in sys.modules
"""


@pytest.fixture
def backend_cli(tmp_path):
    project = Path(__file__).resolve().parents[1]
    shutil.copytree(project / "backend", tmp_path / "backend", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return tmp_path


def _child_environment():
    return {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}


@pytest.mark.parametrize("mode", ["file", "module", "import"])
def test_freshness_guard_entry_points(backend_cli, mode):
    project = Path(__file__).resolve().parents[1]
    script = backend_cli / "scripts/check_source_freshness.py"
    script.parent.mkdir()
    script.write_bytes((project / "scripts/check_source_freshness.py").read_bytes())
    arguments = {
        "file": ["-B", "scripts/check_source_freshness.py", "--help"],
        "module": ["-B", "-S", "-m", "scripts.check_source_freshness", "--help"],
        "import": ["-B", "-S", "-c", "import scripts.check_source_freshness"],
    }[mode]
    result = subprocess.run([sys.executable, *arguments],
                            cwd=backend_cli, env=_child_environment(), capture_output=True,
                            text=True, timeout=30, check=False)
    assert result.returncode == 0, result.stderr
    if mode != "import":
        assert "--max-source-age-hours" in result.stdout


@pytest.mark.parametrize("state", ["legacy", "current", "historical", "unavailable"])
def test_manifest_validation_with_only_backend_importable(backend_cli, state):
    timestamp = "2026-12-14T00:00:00Z"
    def summary(name):
        return dict(dataset=name, row_count=1, quality_status="pass", updated_at_utc=timestamp)
    core = [summary(name) for source in ("github", "stackoverflow") for name in REQUIRED_SOURCE_DATASETS[source]]
    community = [summary(name) for name in REQUIRED_SOURCE_DATASETS["reddit"]]
    payload = dict(
        manifest_version="1.0.0" if state == "legacy" else "1.1.0",
        generated_at_utc=timestamp, source_window_start_utc=timestamp, source_window_end_utc=timestamp,
        quality_gate_status="pass" if state == "legacy" else "pass_with_warnings",
        degraded_mode=state != "legacy", available_sources=["github", "stackoverflow"],
        dataset_summaries=core, total_repos_extraidos=1, total_repos_clasificables=1, so_languages_count=1,
    )
    if state in ("legacy", "current"):
        payload["available_sources"].append("reddit")
        payload["dataset_summaries"].extend(community)
    if state != "legacy":
        payload.update(community_status=state, historical_datasets=community if state == "historical" else [],
                       trend_score_status="blocked_recovery")
    result = subprocess.run([
        sys.executable, "-I", "-B", "-S", "-c", BACKEND_ONLY_CHECK, str(backend_cli / "backend"),
    ], cwd=backend_cli, env=_child_environment(), input=json.dumps(payload),
        capture_output=True, text=True, timeout=30, check=False)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [True, []]


def test_direct_generator_matches_weekly_workflow_without_repository_imports(tmp_path, backend_cli):
    """Only backend is importable; all inputs and outputs belong to this fixture."""
    latest = tmp_path / "datos/latest"
    assets = tmp_path / "frontend/assets/data"
    latest.mkdir(parents=True)
    assets.mkdir(parents=True)
    for dataset in ("github_lenguajes", "so_volumen_preguntas", "reddit_sentimiento_frameworks"):
        (latest / (dataset + ".csv")).write_text("value\n1\n", encoding="utf-8")
    metadata = tmp_path / "datos/metadata"
    metadata.mkdir(parents=True)
    (metadata / "run_manifest.json").write_text(json.dumps({
        "generated_at_utc": "2026-12-14T00:00:00Z", "datasets": [],
    }), encoding="utf-8")
    env = _child_environment()
    env["USE_PUBLIC_RUN_MANIFEST"] = "1"
    result = subprocess.run([
        sys.executable, "-B", "backend/generate_run_manifest.py", "--project-root", ".",
        "--require-metadata", "--from-final-bridges", "--output-dir", "frontend/assets/data",
        "--output-dir", "datos/metadata/remote_assets",
    ], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30, check=False)
    assert result.returncode == 0, result.stderr
    first = (assets / "run_manifest.json").read_bytes()
    assert first == (metadata / "remote_assets/run_manifest.json").read_bytes()
    payload = json.loads(first)
    assert payload["manifest_version"] == "1.0.0"
    assert payload["available_sources"] == ["github", "stackoverflow", "reddit"]
    assert payload["degraded_mode"] is False
    assert payload["quality_gate_status"] == "pass"


def test_generate_manifest_public_writes_output_with_filesystem_fallback(tmp_path):
    latest_dir = tmp_path / "datos" / "latest"
    latest_dir.mkdir(parents=True)
    (latest_dir / "trend_score.csv").write_text(
        "ranking,tecnologia,github_score,so_score,reddit_score,trend_score,fuentes\n1,Python,100,100,0,75,2\n",
        encoding="utf-8",
    )
    (latest_dir / "github_lenguajes.csv").write_text("lenguaje,total_repos\nPython,10\n", encoding="utf-8")
    (latest_dir / "so_volumen_preguntas.csv").write_text(
        "lenguaje,preguntas_nuevas_2025\nPython,20\n",
        encoding="utf-8",
    )

    summary = generate_manifest_public(tmp_path, require_metadata=False)

    assert summary["status"] == "success"
    assert summary["valid"] is True
    assert summary["source_mode"] == "filesystem_fallback"
    assert summary["output_path"] is not None
    assert (tmp_path / "frontend" / "assets" / "data" / "run_manifest.json").exists()


def test_generate_manifest_public_soft_mode_returns_warning_when_invalid(tmp_path):
    summary = generate_manifest_public(tmp_path, require_metadata=False)

    assert summary["status"] == "warning"
    assert summary["valid"] is False
    assert summary["output_path"] is None
    assert not (tmp_path / "frontend" / "assets" / "data" / "run_manifest.json").exists()


def test_generate_manifest_public_required_mode_raises_when_invalid(tmp_path):
    with pytest.raises(RuntimeError):
        generate_manifest_public(tmp_path, require_metadata=True)


def test_generate_manifest_from_final_bridges_writes_both_final_asset_roots(tmp_path):
    latest_dir = tmp_path / "datos" / "latest"
    assets_dir = tmp_path / "frontend" / "assets" / "data"
    remote_dir = tmp_path / "datos" / "metadata" / "remote_assets"
    latest_dir.mkdir(parents=True)
    assets_dir.mkdir(parents=True)
    (latest_dir / "github_lenguajes.csv").write_text("lenguaje,total_repos\nPython,1\n", encoding="utf-8")
    (latest_dir / "so_volumen_preguntas.csv").write_text(
        "lenguaje,preguntas_nuevas_2025\nPython,1\n", encoding="utf-8"
    )
    (latest_dir / "reddit_sentimiento_frameworks.csv").write_text(
        "framework,total_menciones\nPython,1\n", encoding="utf-8"
    )
    (latest_dir / "reddit_temas_emergentes.csv").write_text("tema,menciones\nPython,1\n", encoding="utf-8")
    (latest_dir / "interseccion_github_reddit.csv").write_text("tecnologia,rank\nPython,1\n", encoding="utf-8")
    for filename, dataset, timestamp_field in (
        ("reddit_sentimiento_public.json", "reddit_sentimiento_frameworks", "source_updated_at_utc"),
        ("reddit_temas_history.json", "reddit_temas_emergentes", "generated_at_utc"),
        ("reddit_interseccion_history.json", "interseccion_github_reddit", "generated_at_utc"),
    ):
        (assets_dir / filename).write_text(
            json.dumps(
                {
                    "dataset": dataset,
                    timestamp_field: "2026-08-24T08:17:00Z",
                    "fallback_provenance": {"source": "reddit", "mode": "baseline"},
                }
            ),
            encoding="utf-8",
        )
    (tmp_path / "datos" / "metadata").mkdir(parents=True)
    (tmp_path / "datos" / "metadata" / "run_manifest.json").write_text(
        json.dumps({"generated_at_utc": "2026-08-31T08:17:00Z", "datasets": []}),
        encoding="utf-8",
    )

    summary = generate_manifest_from_final_bridges(
        tmp_path,
        output_dirs=[assets_dir, remote_dir],
        require_metadata=True,
    )

    assert summary["valid"] is True
    frontend_manifest = json.loads((assets_dir / "run_manifest.json").read_text(encoding="utf-8"))
    remote_manifest = json.loads((remote_dir / "run_manifest.json").read_text(encoding="utf-8"))
    assert frontend_manifest == remote_manifest
    assert frontend_manifest["degraded_mode"] is True
    assert frontend_manifest["quality_gate_status"] == "pass_with_warnings"
    assert frontend_manifest["notes"] == "Sources restored from baseline: reddit"
    summaries = {summary["dataset"]: summary["updated_at_utc"] for summary in frontend_manifest["dataset_summaries"]}
    assert summaries["reddit_sentimiento_frameworks"] == "2026-08-24T08:17:00Z"
    assert summaries["reddit_temas_emergentes"] == "2026-08-24T08:17:00Z"
    assert summaries["interseccion_github_reddit"] == "2026-08-24T08:17:00Z"
