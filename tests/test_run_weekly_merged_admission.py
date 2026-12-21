"""Use synthetic completed runs to exercise the merged-data admission entrypoint."""

import json

import pytest

from scripts import run_weekly_merged_admission as runner
from tests.test_prepare_weekly_data_commit import BASE, COMMIT, NEW_TREE

pytest_plugins = ["tests.test_run_weekly_pr_admission"]
MERGE = "e" * 40


@pytest.fixture
def merged_context(pr_context, tmp_path, monkeypatch):
    return _merged_context(pr_context, tmp_path, monkeypatch)


@pytest.fixture
def historical_merged_context(historical_pr_context, tmp_path, monkeypatch):
    return _merged_context(historical_pr_context, tmp_path, monkeypatch)


def _merged_context(pr_context, tmp_path, monkeypatch):
    client, _, event, event_path, now, _ = pr_context
    pr = event["pull_request"]
    event["action"] = "closed"
    pr.update(merged=True, merge_commit_sha=MERGE)
    pr["head"]["ref"] = "data/weekly-recovery-2026-12-07"
    pr.update(number=1, state="closed", merged_by={"id": 17})
    event_path.write_text(json.dumps(event), encoding="utf-8")
    client.main = MERGE
    original = client._request
    def request(method, path, payload=None):
        route = path.removeprefix(client._root)
        if route == "":
            return json.dumps({"owner": {"id": 17}}).encode(), {}
        if route == "/pulls/1":
            return json.dumps(pr).encode(), {}
        if route == "/git/commits/" + MERGE:
            return json.dumps({"sha": MERGE, "tree": {"sha": NEW_TREE}, "parents": [{"sha": BASE}]}).encode(), {}
        return original(method, path, payload)
    client._request = request
    output = tmp_path / "merged-output"
    output.touch()
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(runner, "REPOSITORY", "owner/repo")
    monkeypatch.setattr(runner, "GitHubWeeklyClient", lambda **kwargs: client)
    reconstruct = runner.reconstruct_completed_recovery
    check = runner.check_weekly_recovery_bundle
    monkeypatch.setattr(runner, "reconstruct_completed_recovery",
                        lambda *args, **kwargs: reconstruct(*args, clock=now["clock"], **kwargs))
    monkeypatch.setattr(runner, "check_weekly_recovery_bundle",
                        lambda *args, **kwargs: check(*args, clock=now["clock"], **kwargs))
    return client, event, event_path, output


def test_actual_reconstruction_and_squash_check_emit_merge_identity(merged_context):
    _, _, _, output = merged_context
    result = runner.main()
    assert result["head_sha"] == COMMIT and result["merge_sha"] == MERGE
    assert output.read_text().startswith("merge_sha=" + MERGE + "\ninventory=")


def test_historical_reconstruction_and_squash_check_emit_merge_identity(historical_merged_context):
    _, _, _, output = historical_merged_context
    result = runner.main()
    assert result["head_sha"] == COMMIT and result["merge_sha"] == MERGE
    inventory = json.loads(output.read_text().split("inventory=", 1)[1])
    assert "frontend/assets/data/reddit_interseccion_history.json" in inventory


@pytest.mark.parametrize("defect", ["not_merged", "wrong_event", "wrong_merger", "wrong_tree"])
def test_rejected_merge_emits_no_outputs(merged_context, defect):
    client, event, event_path, output = merged_context
    if defect == "not_merged":
        event["pull_request"]["merged"] = False
    elif defect == "wrong_event":
        event["action"] = "opened"
    elif defect == "wrong_merger":
        event["pull_request"]["merged_by"]["id"] = 18
    else:
        client.commit["tree"]["sha"] = "f" * 40
    event_path.write_text(json.dumps(event), encoding="utf-8")
    with pytest.raises(ValueError):
        runner.main()
    assert output.read_text() == ""
