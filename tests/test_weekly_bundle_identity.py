import hashlib
import json
from dataclasses import replace

import pytest
from scripts.check_weekly_bundle_identity import check_weekly_bundle_identity

from tests.test_etl_run_admission import EXPECTED
from tests.test_weekly_artifact_integrity import archive_and_inventory

pytest_plugins = ["tests.test_etl_run_admission", "tests.test_weekly_artifact_integrity"]


def invoke(api, archive, inventory, *, expected=EXPECTED, **changes):
    api["run"]["created_at"] = "2026-12-14T01:00:00Z"
    api["artifacts"][3]["digest"] = "sha256:" + hashlib.sha256(archive).hexdigest()
    api["jobs"][2]["conclusion"] = "skipped"
    api["artifacts"] = [item for item in api["artifacts"] if not item["name"].startswith("reddit-data-")]
    args = {"artifact_id": 104, "archive": archive, "trusted_inventory": inventory,
            "window_start_utc": "2026-12-14T00:00:00Z", "window_end_utc": "2026-12-15T00:00:00Z"}
    args.update(changes)
    attempt = dict(api["run"], run_started_at=api.get("attempt_started", "2026-12-14T02:00:00Z"))
    attempt.update(api.get("attempt_drift", {}))
    run_reads = 0
    def transport(path):
        nonlocal run_reads
        if path.endswith(f"/attempts/{expected.attempt}"):
            return 200, json.dumps(attempt), {}
        response = api["transport"](path)
        if path.endswith(f"/actions/runs/{expected.run_id}"):
            run_reads += 1
            if run_reads == 6 and api.get("final_drift"):
                changed = dict(api["run"], **api["final_drift"])
                return 200, json.dumps(changed), {}
        return response
    return check_weekly_bundle_identity(transport, expected, **args)


def test_exact_run_attempt_and_archive_identity(api, files):
    archive, inventory = archive_and_inventory(files)
    result = invoke(api, archive, inventory)
    assert result.expected.run_id == 30
    assert result.expected.attempt == 1
    assert result.artifacts[0][1] == 104


def test_completed_success_can_be_rechecked_for_deploy(api, files):
    api["run"].update(status="completed", conclusion="success")
    archive, inventory = archive_and_inventory(files)
    result = invoke(api, archive, inventory, phase="deploy")
    assert result.phase == "deploy"
    assert result.state == ("completed", "success")


@pytest.mark.parametrize("phase", ["aggregate", "history", "invalid"])
def test_identity_rejects_unrelated_phases(api, files, phase):
    archive, inventory = archive_and_inventory(files)
    with pytest.raises(ValueError, match="Invalid identity verification phase"):
        invoke(api, archive, inventory, phase=phase)


@pytest.mark.parametrize("change", ["attempt", "base", "artifact", "expired", "window", "digest", "late_attempt"])
def test_wrong_binding_never_verifies(api, files, change):
    archive, inventory = archive_and_inventory(files)
    options = {}
    if change == "attempt":
        api["run"]["run_attempt"] = 2
    elif change == "base":
        api["run"]["head_sha"] = "c" * 40
    elif change == "artifact":
        options["artifact_id"] = 105
    elif change == "expired":
        api["artifacts"][3]["expired"] = True
    elif change == "window":
        options["window_end_utc"] = "2026-12-14T01:00:00Z"
    elif change == "late_attempt":
        api["attempt_started"] = "2026-12-15T00:00:00Z"
    else:
        inventory[next(iter(inventory))]["sha256"] = "0" * 64
    with pytest.raises(ValueError):
        invoke(api, archive, inventory, **options)


def test_second_attempt_started_after_window_is_rejected(api, files):
    expected = replace(EXPECTED, attempt=2)
    api["run"]["run_attempt"] = 2
    for job in api["jobs"]:
        job["run_attempt"] = 2
    api["artifacts"][3]["name"] = "aggregate-data-30-2"
    api["attempt_started"] = "2026-12-15T00:00:00Z"
    archive, inventory = archive_and_inventory(files)
    with pytest.raises(ValueError, match="Attempt outside expected window"):
        invoke(api, archive, inventory, expected=expected)


def test_contradictory_attempt_state_is_rejected(api, files):
    api["attempt_drift"] = {"status": "completed", "conclusion": "failure"}
    archive, inventory = archive_and_inventory(files)
    with pytest.raises(ValueError, match="Attempt state mismatch"):
        invoke(api, archive, inventory)


@pytest.mark.parametrize("drift", [{"run_attempt": 2}, {"head_sha": "c" * 40}])
def test_final_run_read_rejects_identity_drift(api, files, drift):
    api["final_drift"] = drift
    archive, inventory = archive_and_inventory(files)
    with pytest.raises(ValueError, match="Run identity mismatch"):
        invoke(api, archive, inventory)
