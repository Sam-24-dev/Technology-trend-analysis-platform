"""Pin the offline safety boundaries of the weekly deployment workflows."""

import http.client
import json
import textwrap
from pathlib import Path

import pytest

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
    assert "name: Weekly recovery PR policy" in text
    assert "if: ${{ always() }}" in text and "needs: admission" in text
    assert "run: python -m scripts.run_weekly_pr_admission" in text


@pytest.mark.parametrize("scenario", [
    "normal", "normal_fork", "normal_data", "normal_datos", "normal_data_rename",
    "normal_missing_file", "normal_duplicate_file",
    "weekly", "weekly_skipped", "weekly_failure", "weekly_fork", "weekly_invalid_branch",
    "stale_head", "wrong_pr_number",
    "weekly_cancelled", "head_during_files", "base_during_files", "branch_during_files",
    "closed_during_files", "main_during_files", "same_sha", "closed_same_sha",
    "pagination", "pagination_missing", "removed_data", "removed_code", "renamed_missing_origin",
    "maintenance", "maintenance_wrong_author", "maintenance_wrong_sender", "maintenance_fork",
    "reopened", "synchronize",
    "association_empty", "association_missing", "association_duplicate", "association_stale",
    "association_pages", "maintenance_same_sha", "fork_association",
])
def test_required_pr_policy_rejects_skips_and_data_on_code_branches(tmp_path, monkeypatch, scenario):
    text = (ROOT / ".github/workflows/weekly_recovery_admission.yml").read_text(encoding="utf-8-sig")
    script = textwrap.dedent(text.rsplit("        run: |\n", 1)[1])
    repository = "Sam-24-dev/Technology-trend-analysis-platform"
    sha, base = "a" * 40, "b" * 40
    branch = "feature/code" if not scenario.startswith("weekly") else "data/weekly-recovery-2026-12-21"
    if scenario == "weekly_invalid_branch":
        branch += "-extra"
    if scenario.startswith("maintenance"):
        branch = "maintenance/public-data-contract-update"
    pr = {"number": 140, "state": "open", "changed_files": 1,
          "head": {"sha": sha, "ref": branch, "repo": {"id": 10}},
          "base": {"sha": base, "ref": "main", "repo": {"id": 10}}}
    pr["user"] = {"login": "Sam-24-dev"}
    event = {"number": 140, "action": scenario if scenario in ("reopened", "synchronize") else "opened",
             "pull_request": json.loads(json.dumps(pr)), "sender": {"login": "Sam-24-dev"}}
    paths = [{"filename": "tests/test_example.py"}]
    if scenario == "normal_data":
        paths = [{"filename": "frontend/assets/data/run_manifest.json"}]
    elif scenario == "normal_datos":
        paths = [{"filename": "datos/github_commits_frameworks_monthly.csv"}]
    elif scenario == "normal_data_rename":
        paths = [{"filename": "docs/old_manifest.json", "previous_filename":
                  "frontend/assets/data/run_manifest.json", "status": "renamed"}]
    elif scenario == "normal_missing_file":
        paths = []
    elif scenario == "normal_duplicate_file":
        paths = [{"filename": "tests/test_example.py"}] * 2
        pr["changed_files"] = 2
    elif scenario == "weekly_fork":
        pr["head"]["repo"]["id"] = event["pull_request"]["head"]["repo"]["id"] = 11
    elif scenario == "normal_fork":
        pr["head"]["repo"]["id"] = event["pull_request"]["head"]["repo"]["id"] = 11
    elif scenario == "fork_association":
        pr["head"]["repo"]["id"] = event["pull_request"]["head"]["repo"]["id"] = 11
    elif scenario == "stale_head":
        pr["head"]["sha"] = "c" * 40
    elif scenario == "wrong_pr_number":
        pr["number"] = 141
    if scenario.startswith("maintenance"):
        paths = [{"filename": "frontend/assets/data/run_manifest.json"}]
        if scenario == "maintenance_wrong_author":
            pr["user"]["login"] = "other"
        if scenario == "maintenance_wrong_sender":
            event["sender"]["login"] = "other"
        if scenario == "maintenance_fork":
            pr["head"]["repo"]["id"] = event["pull_request"]["head"]["repo"]["id"] = 11
    if scenario.startswith("pagination"):
        paths = [{"filename": f"tests/case_{i}.py"} for i in range(101)]
        pr["changed_files"] = 102 if scenario == "pagination_missing" else 101
    if scenario in ("removed_data", "removed_code"):
        paths = [{"filename": "datos/old.csv" if scenario == "removed_data" else "tests/old.py",
                  "status": "removed"}]
    if scenario == "renamed_missing_origin":
        paths = [{"filename": "tests/new.py", "status": "renamed"}]
    event_file = tmp_path / "event.json"
    event_file.write_text(json.dumps(event), encoding="utf-8")
    for name, value in {"GITHUB_REPOSITORY": repository, "GITHUB_REPOSITORY_ID": "10",
                        "GITHUB_EVENT_NAME": "pull_request_target", "GITHUB_EVENT_PATH": str(event_file),
                        "GITHUB_TOKEN": "synthetic", "ADMISSION_RESULT":
                        "success" if scenario in ("weekly", "weekly_fork", "weekly_invalid_branch") else
                        "failure" if scenario == "weekly_failure" else
                        "cancelled" if scenario == "weekly_cancelled" else "skipped"}.items():
        monkeypatch.setenv(name, value)
    responses = {"": {"full_name": repository, "default_branch": "main", "id": 10},
                 "/pulls/140": pr, "/git/ref/heads/main": {"object": {"sha": base}}}
    requests = []

    class Connection:
        def __init__(self, host, timeout):
            assert host == "api.github.com" and timeout == 30

        def request(self, method, path, headers):
            assert method == "GET" and headers["User-Agent"] == "weekly-pr-policy"
            requests.append(path)

        def getresponse(self):
            path = requests[-1].removeprefix("/repos/" + repository)
            if path.startswith("/pulls/140/files?"):
                page = int(path.rsplit("=", 1)[1])
                body = [dict(item, status=item.get("status", "modified"))
                        for item in paths[(page - 1) * 100:page * 100]]
                if scenario.endswith("_during_files"):
                    if scenario == "head_during_files":
                        pr["head"]["sha"] = "d" * 40
                    elif scenario == "base_during_files":
                        pr["base"]["sha"] = "d" * 40
                    elif scenario == "branch_during_files":
                        pr["head"]["ref"] = "feature/changed"
                    elif scenario == "closed_during_files":
                        pr["state"] = "closed"
                    else:
                        responses["/git/ref/heads/main"]["object"]["sha"] = "d" * 40
            elif path.startswith("/pulls?state=open"):
                associated = json.loads(json.dumps(pr))
                associated.pop("changed_files")  # The list API omits fields from GET /pulls/{number}.
                other = json.loads(json.dumps(pr))
                other["number"] = 141
                body = [associated]
                if scenario in ("same_sha", "maintenance_same_sha"):
                    body.append(other)
                elif scenario == "association_empty":
                    body = []
                elif scenario == "association_missing":
                    other["head"]["sha"] = "e" * 40
                    body = [other]
                elif scenario == "association_duplicate":
                    body *= 2
                elif scenario == "association_stale":
                    body[0]["head"]["sha"] = "e" * 40
                elif scenario == "association_pages":
                    others = [dict(other, number=i, head=dict(other["head"], sha="e" * 40))
                              for i in range(200, 300)]
                    body = others if path.endswith("=1") else [associated]
            else:
                body = responses[path]

            class Response:
                status = 200

                def read(self, _limit):
                    return json.dumps(body).encode("utf-8")

            return Response()

        def close(self):
            pass

    monkeypatch.setattr(http.client, "HTTPSConnection", Connection)
    if scenario in ("normal", "normal_fork", "weekly", "closed_same_sha", "pagination",
                    "removed_code", "maintenance", "reopened", "synchronize", "association_pages",
                    "fork_association"):
        exec(compile(script, "weekly_recovery_admission.yml", "exec"), {"__name__": "__main__"})
        assert requests[-1].endswith("/git/ref/heads/main")
    else:
        with pytest.raises(ValueError):
            exec(compile(script, "weekly_recovery_admission.yml", "exec"), {"__name__": "__main__"})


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
