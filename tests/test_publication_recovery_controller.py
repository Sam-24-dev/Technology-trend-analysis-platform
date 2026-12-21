"""Controller scheduling and bounded transport retries; no real services."""

from pathlib import Path

import pytest

from scripts import run_weekly_publication_recovery as controller
from scripts import github_weekly_client, recover_weekly_publication
from quality import source_freshness

pytest_plugins = ["tests.test_run_weekly_publish"]


@pytest.fixture
def context(active_run, tmp_path, monkeypatch):
    _, publisher, _, clock = active_run
    monkeypatch.setattr(github_weekly_client, "REPOSITORY", "owner/repo")
    monkeypatch.setattr(github_weekly_client, "GitHubWeeklyClient", lambda **_: publisher)
    monkeypatch.setattr(source_freshness, "recovery_execution_time", lambda: clock["clock"]())
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_run")
    publisher.weekly_workflow_id = lambda: 20
    output = tmp_path / "output"
    output.touch()
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    return publisher, output


def test_discovery_without_branch_never_requires_write_token(context, monkeypatch):
    publisher, output = context
    monkeypatch.delenv("TTAP_PUBLISH_TOKEN", raising=False)
    assert controller.main(["--discover"]) == {"pending": False}
    assert output.read_text() == "pending=false\n"
    assert not any(method == "POST" for method, _ in publisher.calls)


def test_recovery_reconciles_after_bounded_transport_failures(context, monkeypatch):
    publisher, _ = context
    publisher.branches["data/weekly-recovery-2026-12-07"] = "d" * 40
    calls, waits = [], []
    def recover(*a, **kw):
        calls.append(kw)
        if len(calls) < 3:
            raise OSError("lost response")
        return {"action": "reuse_pr", "number": 1}
    monkeypatch.setattr(recover_weekly_publication, "recover_weekly_publication", recover)
    monkeypatch.setattr(controller.time, "sleep", waits.append)
    assert controller.main([])["number"] == 1
    assert len(calls) == 3 and waits == [10, 10]


def test_invalid_evidence_is_not_retried(context, monkeypatch):
    publisher, _ = context
    publisher.branches["data/weekly-recovery-2026-12-07"] = "d" * 40
    def reject(*a, **kw):
        raise ValueError("expired")
    monkeypatch.setattr(recover_weekly_publication, "recover_weekly_publication", reject)
    monkeypatch.setattr(controller.time, "sleep", lambda _: pytest.fail("Invalid evidence must not retry"))
    with pytest.raises(ValueError, match="expired"):
        controller.main([])


@pytest.mark.parametrize("state", ["open", "closed", "merged"])
def test_existing_matching_pr_does_not_trigger_hourly_recovery(context, state):
    publisher, output = context
    branch = "data/weekly-recovery-2026-12-07"
    publisher.branches[branch] = "d" * 40
    publisher.create_pull_request(branch, "main")
    publisher.prs[0]["state"] = state
    assert controller.main(["--discover"]) == {"pending": False}
    assert output.read_text() == "pending=false\n"


def test_automatic_recovery_is_disabled_until_separate_activation():
    workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/weekly_publication_recovery.yml").read_text()
    assert "workflow_run:" in workflow and "types: [completed]" in workflow
    assert 'cron: "47 * * * *"' in workflow
    assert "vars.TTAP_RECOVERY_ENABLED == 'true'" in workflow
    assert "group: etl-pipeline" in workflow and "cancel-in-progress: false" in workflow
    assert "persist-credentials: false" in workflow
    assert "run_recovery_source" not in workflow and "deploy" not in workflow
