"""Protect manual-merge deployment and published-asset verification."""

from pathlib import Path

from quality.weekly_artifact_integrity import CORE_UI_PATHS

WORKFLOW = Path(__file__).resolve().parent.parent / ".github/workflows/deploy_frontend.yml"


def _step(content, name):
    return content.split(f"- name: {name}", 1)[1].split("\n      - name:", 1)[0]


def test_deploy_only_follows_manually_merged_weekly_pr():
    content = WORKFLOW.read_text(encoding="utf-8-sig")
    triggers = content.split("on:", 1)[1].split("permissions:", 1)[0]
    assert "pull_request_target:" in triggers and "types: [closed]" in triggers
    assert "branches: [main]" in triggers
    assert "push:" not in triggers
    assert "workflow_run:" not in triggers and "workflow_dispatch:" not in triggers
    assert "github.event.pull_request.merged == true" in content
    assert "startsWith(github.event.pull_request.head.ref, 'data/weekly-recovery-')" in content


def test_deploy_requires_exact_admitted_squash_merge_and_rechecks_before_publish():
    content = WORKFLOW.read_text(encoding="utf-8-sig")
    first = _step(content, "Admit manually merged data")
    checkout = _step(content, "Check out the exact admitted merge")
    recheck = _step(content, "Revalidate immediately before deploy")
    assert "python -m scripts.run_weekly_merged_admission" in first
    assert "ref: ${{ steps.admit.outputs.merge_sha }}" in checkout
    assert "persist-credentials: false" in checkout
    assert "python -m scripts.run_weekly_merged_admission" in recheck
    assert content.index("Revalidate immediately before deploy") < content.index("Deploy admitted frontend to GitHub Pages")
    assert "continue-on-error:" not in content


def test_deploy_checks_staged_and_public_assets_without_stubs_or_old_score():
    content = WORKFLOW.read_text(encoding="utf-8-sig")
    stage = _step(content, "Verify staged public assets")
    live = _step(content, "Verify published manifest and assets")
    assert "python -m scripts.check_staged_weekly_pages" in stage
    assert "TTAP_ADMITTED_INVENTORY: ${{ steps.admit.outputs.inventory }}" in stage
    assert "python -m scripts.check_live_weekly_pages" in live
    assert "TTAP_MERGE_SHA: ${{ steps.admit.outputs.merge_sha }}" in live
    assert content.index("Verify staged public assets") < content.index("Deploy admitted frontend to GitHub Pages")
    assert "cp frontend/assets/data/* frontend/build/web/assets/data/" in content
    assert not any("reddit" in path or "trend_score" in path for path in CORE_UI_PATHS)
    assert "|| true" not in content and "keeping local stubs" not in content
