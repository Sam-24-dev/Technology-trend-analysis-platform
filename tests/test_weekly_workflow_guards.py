"""Pin the offline safety boundaries of the weekly deployment workflows."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_deploy_requires_merged_weekly_pr_and_admits_before_checkout_and_deploy():
    text = (ROOT / ".github/workflows/deploy_frontend.yml").read_text(encoding="utf-8-sig")
    assert "pull_request_target:" in text and "types: [closed]" in text
    assert "workflow_run:" not in text
    assert "github.event.pull_request.merged == true" in text
    assert "startsWith(github.event.pull_request.head.ref, 'data/weekly-recovery-')" in text
    assert text.index("run: python -m scripts.run_weekly_merged_admission") < text.index("ref: ${{ steps.admit.outputs.merge_sha }}")
    assert text.index("run: python -m scripts.check_staged_weekly_pages") < text.index("uses: peaceiris/actions-gh-pages@")
    assert "cp frontend/assets/data/* frontend/build/web/assets/data/" in text
    assert text.rindex("run: python -m scripts.run_weekly_merged_admission") < text.index("uses: peaceiris/actions-gh-pages@")
    assert text.index("uses: peaceiris/actions-gh-pages@") < text.index("run: python -m scripts.check_live_weekly_pages")


def test_admission_executes_base_code_and_publishes_head_bound_check():
    text = (ROOT / ".github/workflows/weekly_recovery_admission.yml").read_text(encoding="utf-8-sig")
    assert "pull_request_target:" in text and "checks: write" in text
    assert text.index("Resolve trusted pre-merge code") < text.index("uses: actions/checkout@")
    assert "ref: ${{ steps.context.outputs.trusted_sha }}" in text
    assert "persist-credentials: false" in text
    assert "run: python -m scripts.run_weekly_pr_admission" in text
    assert "github.event.pull_request.head.sha }}" not in text


def test_weekly_etl_uses_admitted_source_artifacts_and_no_direct_push():
    text = (ROOT / ".github/workflows/etl_semanal.yml").read_text(encoding="utf-8-sig")
    assert 'cron: "17 8 * * 1"' in text and "workflow_dispatch:" in text and "cancel-in-progress: false" in text
    assert "git push" not in text and "git add" not in text
    assert "job_reddit:" in text and "if: ${{ false }}" in text
    assert "needs.job_reddit.result == 'skipped'" in text
    assert "python -m scripts.run_recovery_source --source github" in text
    assert "python -m scripts.run_recovery_source --source stackoverflow" in text
    assert "python -m scripts.stage_weekly_source --source github" in text
    assert "python -m scripts.stage_weekly_source --source stackoverflow" in text
    assert "python -m scripts.run_weekly_aggregate" in text and "python -m scripts.run_weekly_publish" in text
    assert "node scripts/weekly_app_token.cjs" in text and "TTAP_PUBLISH_TOKEN:" in text
    for source in ("github", "stackoverflow", "aggregate"):
        assert f"{source}-data-${{{{ github.run_id }}}}-${{{{ github.run_attempt }}}}" in text


def test_backend_ci_runs_app_token_tests():
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8-sig")
    assert "node --test tests/test_weekly_app_token.cjs" in text


def test_windows_ci_prepares_isolated_complete_backend_validation():
    text = (ROOT / ".github/workflows/weekly_recovery_windows.yml").read_text(encoding="utf-8-sig")
    assert "runs-on: windows-2022" in text and "persist-credentials: false" in text
    assert "detect-secrets==1.5.0" in text
    assert "GIT_ALLOW_PROTOCOL='file'" in text and "GIT_TERMINAL_PROMPT='0'" in text
    assert "github.event.pull_request.head.sha" in text and "PSModuleAnalysisCachePath" in text
    assert "PSMODULEPATH" in text and "--collect-only" in text and "--junitxml=" in text
    assert "set(nodes) != set(statuses)" in text and "counts[name] for name in ('failure', 'error', 'skipped')" in text
    assert "filename.replace('\\\\', '/') + separator + case" in text
    assert "line.strip().replace('\\\\', '/')" not in text
    assert "upload-artifact" not in text and "ExecutionPolicy Bypass" not in text
