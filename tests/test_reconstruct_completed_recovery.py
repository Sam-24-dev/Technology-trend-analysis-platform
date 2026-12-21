"""Rebuild completed-run evidence without trusting the bundle's inventory."""

from datetime import timedelta

import pytest

from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS
from scripts.reconstruct_completed_recovery import reconstruct_completed_recovery
from tests.test_etl_run_admission import EXPECTED

pytest_plugins = ["tests.test_run_weekly_publish"]


@pytest.fixture
def completed(active_run, api, tmp_path):
    reader, _, _, context = active_run
    api["run"].update(status="completed", conclusion="success")
    reader.attempt.update(status="completed", conclusion="success")
    output = tmp_path / "completed"
    output.mkdir()
    return reader, context, output


def test_real_completed_reconstruction_rebuilds_exact_admitted_bundle(completed):
    client, context, output = completed
    result = reconstruct_completed_recovery(client, EXPECTED, artifact_id=104,
                                            output_root=output, clock=context["clock"])
    assert set(result["inventory"]) == CORE_UI_PATHS
    assert result["archive"] == client.artifacts[104]
    assert result["created_utc"] == "2026-12-13T08:30:00Z"


def test_completed_historical_reconstruction_rechecks_immutable_base(active_historical, api, tmp_path):
    client, _, _, context = active_historical
    api["run"].update(status="completed", conclusion="success")
    client.attempt.update(status="completed", conclusion="success")
    output = tmp_path / "completed-historical"
    output.mkdir()
    result = reconstruct_completed_recovery(client, EXPECTED, artifact_id=104,
                                            output_root=output, clock=context["clock"])
    assert set(result["inventory"]) == CORE_UI_PATHS | HISTORICAL_PATHS
    assert result["historical_archive"]["git_commit"] == EXPECTED.sha
    assert result["archive"] == client.artifacts[104]


@pytest.mark.parametrize("defect", ["failed_run", "source_log", "aggregate", "source_artifact", "expired"])
def test_completed_reconstruction_rejects_bad_evidence(completed, api, defect):
    client, context, output = completed
    clock = context["clock"]
    if defect == "failed_run":
        api["run"]["conclusion"] = "failure"
    elif defect == "source_log":
        client.logs[1] = b"2026-12-13T19:00:00Z missing evidence\n"
    elif defect == "aggregate":
        client.artifacts[104] += b"tampered"
    elif defect == "source_artifact":
        client.artifacts[101] += b"tampered"
    else:
        def clock():
            return context["clock"]() + timedelta(days=9)
    with pytest.raises(ValueError):
        reconstruct_completed_recovery(client, EXPECTED, artifact_id=104, output_root=output, clock=clock)
    assert not (output / "bundle").exists()
