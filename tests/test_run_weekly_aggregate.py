"""Test the Actions aggregate entrypoint without credentials or network."""

import json
from pathlib import Path

import pytest

from scripts import run_weekly_aggregate as runner
from tests.test_community_recovery_manifest import archive as historical_fixture
from tests.test_run_recovery_source import source_evidence
from tests.test_prepare_weekly_recovery import Client

pytest_plugins = ["tests.test_build_admitted_weekly_bundle"]


@pytest.fixture
def context(tmp_path, monkeypatch):
    output = tmp_path / "job-output"
    output.touch()
    values = {
        "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": runner.REPOSITORY, "GITHUB_REF": "refs/heads/main",
        "GITHUB_REPOSITORY_ID": "10", "GITHUB_RUN_ID": "30", "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_SHA": "a" * 40, "GITHUB_TOKEN": "synthetic-token", "RUNNER_TEMP": str(tmp_path),
        "GITHUB_OUTPUT": str(output), "TTAP_GITHUB_SOURCE_ARTIFACT_ID": "101",
        "TTAP_STACKOVERFLOW_SOURCE_ARTIFACT_ID": "102",
        "TTAP_GITHUB_RECOVERY_EVIDENCE": json.dumps(source_evidence("github")),
        "TTAP_STACKOVERFLOW_RECOVERY_EVIDENCE": json.dumps(source_evidence("stackoverflow")),
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    observed = {}
    class FakeClient:
        def __init__(self, **kwargs):
            observed["client"] = kwargs
        def weekly_workflow_id(self):
            return 20
        def transport(self, path):
            return 200, json.dumps({"created_at": "2026-12-15T09:00:00Z"}), {}
    def prepare(client, expected, **kwargs):
        observed["expected"] = expected
        observed["prepare"] = kwargs
        return {"bundle": kwargs["output_root"] / "bundle"}
    monkeypatch.setattr(runner, "GitHubWeeklyClient", FakeClient)
    monkeypatch.setattr(runner, "load_base_historical", lambda *args, **kwargs: (None, None))
    monkeypatch.setattr(runner, "prepare_weekly_recovery", prepare)
    monkeypatch.setattr(runner, "enforce_recovery_asset_policy",
                        lambda **kwargs: observed.update(asset_policy=kwargs))
    return output, observed


def test_delayed_run_uses_weekly_window_and_job_output(context):
    output, observed = context
    runner.main()
    args = observed["prepare"]
    assert args["window_start_utc"] == "2026-12-14T08:17:00Z"
    assert args["window_end_utc"] == "2026-12-21T08:17:00Z"
    assert args["source_ids"] == {"github": 101, "stackoverflow": 102}
    assert observed["expected"].attempt == 1 and observed["expected"].sha == "a" * 40
    assert Path(output.read_text().strip().removeprefix("bundle_path=")).parent == args["output_root"]


@pytest.mark.parametrize("field,value", [("GITHUB_ACTIONS", "false"), ("GITHUB_REF", "refs/heads/other"),
                                         ("GITHUB_REPOSITORY", "other/repo"), ("GITHUB_RUN_ATTEMPT", "01"),
                                         ("TTAP_GITHUB_SOURCE_ARTIFACT_ID", "0"), ("GITHUB_SHA", "bad")])
def test_invalid_runner_context_never_emits_bundle(context, monkeypatch, field, value):
    output, observed = context
    monkeypatch.setenv(field, value)
    with pytest.raises(ValueError):
        runner.main()
    assert output.read_text() == ""
    assert "prepare" not in observed


def test_failed_admission_does_not_emit_bundle(context, monkeypatch):
    output, _ = context
    def fail(*args, **kwargs):
        raise ValueError("synthetic admission failure")
    monkeypatch.setattr(runner, "prepare_weekly_recovery", fail)
    with pytest.raises(ValueError, match="synthetic admission failure"):
        runner.main()
    assert output.read_text() == ""


def test_asset_policy_failure_does_not_emit_bundle(context, monkeypatch):
    output, _ = context
    def fail(**kwargs):
        raise ValueError("synthetic asset policy failure")
    monkeypatch.setattr(runner, "enforce_recovery_asset_policy", fail)
    with pytest.raises(ValueError, match="synthetic asset policy failure"):
        runner.main()
    assert output.read_text() == ""


@pytest.mark.parametrize("defect", [None, "job_log", "artifact", "historical", "historical_corrupt"])
def test_entrypoint_runs_real_admission_and_builder(source_snapshot, api, tmp_path, monkeypatch, defect):
    """Only GitHub transport and the clock are synthetic; the builder is real."""
    snapshot, artifacts, evidence = source_snapshot
    client = Client(api, artifacts, evidence)
    client.weekly_workflow_id = lambda: 20
    output = tmp_path / "output"
    output.touch()
    values = {
        "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "owner/repo", "GITHUB_REF": "refs/heads/main",
        "GITHUB_REPOSITORY_ID": "10", "GITHUB_RUN_ID": "30", "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_SHA": "a" * 40, "GITHUB_TOKEN": "synthetic-token", "RUNNER_TEMP": str(tmp_path),
        "GITHUB_OUTPUT": str(output), "TTAP_GITHUB_SOURCE_ARTIFACT_ID": "101",
        "TTAP_STACKOVERFLOW_SOURCE_ARTIFACT_ID": "102",
        "TTAP_GITHUB_RECOVERY_EVIDENCE": json.dumps(evidence["github"]),
        "TTAP_STACKOVERFLOW_RECOVERY_EVIDENCE": json.dumps(evidence["stackoverflow"]),
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(runner, "REPOSITORY", "owner/repo")
    monkeypatch.setattr(runner, "GitHubWeeklyClient", lambda **kwargs: client)
    real_history = runner.load_base_historical
    monkeypatch.setattr(runner, "load_base_historical",
                        lambda *args, **kwargs: real_history(*args, clock=snapshot["clock"], **kwargs))
    real_prepare = runner.prepare_weekly_recovery
    monkeypatch.setattr(runner, "prepare_weekly_recovery",
                        lambda *args, **kwargs: real_prepare(*args, clock=snapshot["clock"], **kwargs))

    if defect in ("historical", "historical_corrupt"):
        history = tmp_path / "reviewed-history"
        history.mkdir()
        _, frozen = historical_fixture(history)
        for path, data in frozen.items():
            client.git._add(client.git.before, path.relative_to(history).as_posix(), data)
        if defect == "historical_corrupt":
            client.git._add(client.git.before, "frontend/assets/data/reddit_interseccion_history.json", b"invalid")

    if defect == "job_log":
        client.logs[1] = b"2026-12-13T19:00:00Z missing evidence\n"
    elif defect == "artifact":
        client.artifacts[101] += b"tampered"
    if defect in ("job_log", "artifact", "historical_corrupt"):
        with pytest.raises(ValueError):
            runner.main()
        assert output.read_text() == ""
        return

    runner.main()

    bundle = Path(output.read_text().strip().removeprefix("bundle_path="))
    manifest = json.loads((bundle / "frontend/assets/data/run_manifest.json").read_bytes())
    assert manifest["available_sources"] == ["github", "stackoverflow"]
    assert manifest["community_status"] == ("historical" if defect == "historical" else "unavailable")
    assert manifest["trend_score_status"] == "blocked_recovery"
    assert set(client.downloads) == {101, 102}
    assert not any("trend_score" in path.name for path in bundle.rglob("*"))
    if defect == "historical":
        assert {row["updated_at_utc"] for row in manifest["historical_datasets"]} == {"2026-11-16T03:00:00Z"}
    else:
        assert not any("reddit" in path.name for path in bundle.rglob("*"))
