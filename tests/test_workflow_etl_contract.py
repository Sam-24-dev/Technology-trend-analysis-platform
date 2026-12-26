"""Protect the weekly recovery workflow and its source-artifact boundaries."""

from pathlib import Path

import pytest

from quality.source_freshness import REQUIRED_SOURCE_DATASETS
from quality.weekly_artifact_integrity import CORE_UI_PATHS
from scripts.run_recovery_source import validate_source_evidence

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / ".github/workflows/etl_semanal.yml"


def test_source_jobs_refuse_dispatch_outside_main():
    content = WORKFLOW_PATH.read_text(encoding="utf-8-sig")
    github = content.split("  job_github:", 1)[1].split("  job_stackoverflow:", 1)[0]
    stackoverflow = content.split("  job_stackoverflow:", 1)[1].split("  job_reddit:", 1)[0]
    assert "if: ${{ github.ref == 'refs/heads/main' }}" in github
    assert "if: ${{ github.ref == 'refs/heads/main' }}" in stackoverflow


def test_only_the_github_source_job_can_read_issues():
    """Without issues: read, search silently answers is:issue with pull requests."""
    content = WORKFLOW_PATH.read_text(encoding="utf-8-sig")
    job = content.split("  job_github:", 1)[1].split("  job_stackoverflow:", 1)[0]
    declared = job.split("    permissions:\n", 1)[1].split("    outputs:", 1)[0]
    assert sorted(line.strip() for line in declared.splitlines() if line.strip()) == [
        "actions: read", "contents: read", "issues: read", "pull-requests: read"]
    assert [line.strip() for line in content.splitlines()].count("issues: read") == 1


def _load_workflow_text():
    return WORKFLOW_PATH.read_text(encoding="utf-8-sig")


def _job(content, name, next_name=None):
    value = content.split(f"  {name}:", 1)[1]
    return value.split(f"  {next_name}:", 1)[0] if next_name else value


def _evidence(source):
    names = REQUIRED_SOURCE_DATASETS[source]
    return {"summaries": [{"dataset": name, "row_count": 1, "quality_status": "pass",
                           "updated_at_utc": "2026-12-14T00:00:00Z"} for name in names],
            "sha256": {f"datos/latest/{name}.csv": "a" * 64 for name in names}}


def test_workflow_has_parallel_source_jobs_and_aggregate_dependency_graph():
    content = _load_workflow_text()
    for name in ("job_github", "job_stackoverflow", "job_reddit", "job_aggregate", "job_publish"):
        assert f"  {name}:" in content
    aggregate = _job(content, "job_aggregate", "job_publish")
    assert "needs: [job_github, job_stackoverflow, job_reddit]" in aggregate
    assert "needs.job_github.result == 'success'" in aggregate
    assert "needs.job_stackoverflow.result == 'success'" in aggregate
    assert "needs.job_reddit.result == 'skipped'" in aggregate


def test_workflow_artifact_handoff_contract_is_defined():
    content = _load_workflow_text()
    for source in ("github", "stackoverflow", "aggregate"):
        assert f"name: {source}-data-${{{{ github.run_id }}}}-${{{{ github.run_attempt }}}}" in content
    assert content.count("if-no-files-found: error") == 3
    assert "python -m scripts.stage_weekly_source --source github" in content
    assert "python -m scripts.stage_weekly_source --source stackoverflow" in content
    assert "TTAP_AGGREGATE_ARTIFACT_ID: ${{ needs.job_aggregate.outputs.artifact_id }}" in content
    assert "python -m scripts.run_weekly_aggregate" in content
    assert "python -m scripts.run_weekly_publish" in content
    assert "name: reddit-data" not in content


def test_workflow_handoffs_required_github_monthly_dataset():
    dataset = "github_commits_frameworks_monthly"
    assert dataset in REQUIRED_SOURCE_DATASETS["github"]
    evidence = _evidence("github")
    evidence["sha256"].pop(f"datos/latest/{dataset}.csv")
    with pytest.raises(ValueError):
        validate_source_evidence("github", evidence)


def test_workflow_handoffs_required_github_ai_insights_dataset():
    dataset = "github_ai_repos_insights"
    assert dataset in REQUIRED_SOURCE_DATASETS["github"]
    evidence = _evidence("github")
    evidence["summaries"] = [item for item in evidence["summaries"] if item["dataset"] != dataset]
    with pytest.raises(ValueError):
        validate_source_evidence("github", evidence)


def test_workflow_publish_gate_and_bridge_asset_paths():
    content = _load_workflow_text()
    publish = _job(content, "job_publish")
    assert "needs.job_aggregate.result == 'success'" in publish
    assert "needs.job_github.result == 'success'" in publish
    assert "needs.job_stackoverflow.result == 'success'" in publish
    assert "needs.job_reddit.result == 'skipped'" in publish
    assert "git push" not in publish and "git add" not in publish
    for name in ("github_lenguajes.csv", "so_volumen_preguntas.csv", "run_manifest.json"):
        assert f"frontend/assets/data/{name}" in CORE_UI_PATHS
    assert not any("reddit" in path or "trend_score" in path for path in CORE_UI_PATHS)


def test_workflow_uses_strict_latest_only_source_outputs():
    content = _load_workflow_text()
    assert 'TTAP_RECOVERY_STRICT: "1"' in content
    assert 'DATA_WRITE_LEGACY_CSV: "0"' in content
    assert 'DATA_WRITE_LATEST_CSV: "1"' in content
    assert 'DATA_WRITE_HISTORY_CSV: "0"' in content
    assert 'EXPORT_HISTORY_BRIDGE_JSON: "0"' in content
    assert "backend/trend_score.py" not in content


def test_workflow_generates_manifest_from_verified_recovery_bundle():
    content = _load_workflow_text()
    aggregate = _job(content, "job_aggregate", "job_publish")
    assert aggregate.index("python -m scripts.run_weekly_aggregate") < aggregate.index("Upload exact-attempt aggregate")
    assert "TTAP_GITHUB_RECOVERY_EVIDENCE:" in aggregate
    assert "TTAP_STACKOVERFLOW_RECOVERY_EVIDENCE:" in aggregate
    assert "frontend/assets/data/run_manifest.json" in CORE_UI_PATHS


def test_workflow_no_longer_downloads_nltk_data():
    assert "Download NLTK data" not in _load_workflow_text()


def test_weekly_schedule_avoids_top_of_hour_and_keeps_publish_safeguards():
    content = _load_workflow_text()
    assert 'cron: "17 8 * * 1"' in content
    assert "workflow_dispatch:" in content
    assert "group: etl-pipeline" in content and "cancel-in-progress: false" in content
    assert "python -m scripts.run_weekly_aggregate" in content
    assert "python -m scripts.run_weekly_publish" in content


def test_workflow_reddit_absence_is_explicit_and_does_not_create_package():
    content = _load_workflow_text()
    reddit = _job(content, "job_reddit", "job_aggregate")
    assert "if: ${{ false }}" in reddit
    assert "reddit-data" not in reddit and "backend/reddit_etl.py" not in reddit
    assert "needs.job_reddit.result == 'skipped'" in _job(content, "job_aggregate", "job_publish")


def test_workflow_home_highlights_come_from_verified_core_bundle():
    assert "frontend/assets/data/home_highlights.json" in CORE_UI_PATHS
    assert "python -m scripts.run_weekly_aggregate" in _load_workflow_text()
    assert not any("trend_score" in path for path in CORE_UI_PATHS)


def test_workflow_never_derives_intersection_from_unavailable_reddit():
    content = _load_workflow_text()
    assert "--intersection-only" not in content
    assert "backend/reddit_etl.py" not in content
    assert "backend/trend_score.py" not in content
    assert not any("reddit" in path for path in CORE_UI_PATHS)
