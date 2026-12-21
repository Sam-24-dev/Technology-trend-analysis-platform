"""Recover only independently verified completed producer artifacts."""

from datetime import timedelta

import pytest

from scripts.check_etl_run_admission import JOBS, admit
from scripts.reconstruct_completed_recovery import reconstruct_completed_recovery
from tests.test_etl_run_admission import EXPECTED

pytest_plugins = ["tests.test_run_weekly_publish"]


@pytest.fixture
def recovery_case(active_run, api, tmp_path):
    reader, _, _, context = active_run
    api["run"].update(status="completed", conclusion="failure")
    reader.attempt.update(status="completed", conclusion="failure")
    next(job for job in api["jobs"] if job["name"] == JOBS["publish"])["conclusion"] = "failure"
    output = tmp_path / "recovery"
    output.mkdir()
    return reader, context, output, api


@pytest.mark.parametrize("outcome", ["failure", "cancelled", "timed_out", "success"])
def test_recovery_rebuilds_exact_original_attempt(recovery_case, outcome):
    client, context, output, api = recovery_case
    for run in (api["run"], client.attempt):
        run["conclusion"] = outcome
    next(job for job in api["jobs"] if job["name"] == JOBS["publish"])["conclusion"] = outcome
    result = reconstruct_completed_recovery(client, EXPECTED, artifact_id=104,
        output_root=output, clock=context["clock"], recovery=True)
    assert result["archive"] == client.artifacts[104]
    assert result["created_utc"] == "2026-12-13T08:30:00Z"
    assert (output / "bundle/frontend/assets/data/run_manifest.json").is_file()


def test_recovery_uses_old_attempt_even_when_latest_attempt_is_active(recovery_case):
    client, context, output, api = recovery_case
    api["run"].update(run_attempt=2, status="in_progress", conclusion=None)
    result = reconstruct_completed_recovery(client, EXPECTED, artifact_id=104,
        output_root=output, clock=context["clock"], recovery=True)
    assert result["archive"] == client.artifacts[104]
    assert all("/attempts/2" not in call for call in api["calls"])


@pytest.mark.parametrize("damage", ["github", "stackoverflow", "aggregate", "reddit", "publish",
                                   "attempt", "attempt_repo", "active", "digest", "log", "expired"])
def test_recovery_rejects_invalid_or_ineligible_original_evidence(recovery_case, damage):
    client, context, output, api = recovery_case
    clock = context["clock"]
    if damage in ("github", "stackoverflow", "aggregate", "reddit", "publish"):
        next(job for job in api["jobs"] if job["name"] == JOBS[damage])["conclusion"] = (
            "success" if damage in ("reddit", "publish") else "failure")
    elif damage == "attempt":
        client.attempt["run_attempt"] = 2
    elif damage == "attempt_repo":
        client.attempt["repository"] = {"id": 11, "full_name": "owner/repo"}
    elif damage == "active":
        client.attempt.update(status="in_progress", conclusion=None)
    elif damage == "digest":
        client.artifacts[104] += b"tampered"
    elif damage == "log":
        client.logs[1] = b"unverified"
    else:
        def clock():
            return context["clock"]() + timedelta(days=9)
    with pytest.raises(ValueError):
        reconstruct_completed_recovery(client, EXPECTED, artifact_id=104,
            output_root=output, clock=clock, recovery=True)
    assert not (output / "bundle").exists()


def test_failed_original_remains_ineligible_for_normal_deploy(recovery_case):
    client, _, output, _ = recovery_case
    with pytest.raises(ValueError):
        admit(client.transport, EXPECTED, "deploy", native_ids={"aggregate": 104},
              reddit_status="unavailable", community_unavailable=True)
    with pytest.raises(ValueError):
        reconstruct_completed_recovery(client, EXPECTED, artifact_id=104,
            output_root=output, recovery=False)
    assert not (output / "bundle").exists()
