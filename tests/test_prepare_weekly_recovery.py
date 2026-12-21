"""Run real admission and builder with synthetic GitHub transport and artifacts."""

import json
from datetime import timedelta

import pytest

from scripts.prepare_weekly_recovery import prepare_weekly_recovery
from scripts.run_recovery_source import EVIDENCE_MARKER
from tests.test_etl_run_admission import EXPECTED

pytest_plugins = ["tests.test_build_admitted_weekly_bundle"]
WINDOW = {"window_start_utc": "2026-12-07T08:17:00Z", "window_end_utc": "2026-12-14T08:17:00Z"}


class Client:
    def __init__(self, api, artifacts, evidence):
        from tests.test_prepare_weekly_data_commit import FakeClient
        self.git = FakeClient()
        self._root = self.git._root
        api["run"]["created_at"] = "2026-12-13T08:30:00Z"
        self.attempt = dict(api["run"], run_started_at="2026-12-13T09:00:00Z")
        for job in api["jobs"][:2]:
            job.update(started_at="2026-12-13T09:00:00Z", completed_at="2026-12-13T19:00:00Z")
        def transport(path):
            if path.endswith("/attempts/1"):
                return 200, json.dumps(self.attempt), {}
            return api["transport"](path)
        self.transport = transport
        self.artifacts = {item["id"]: item["archive"] for item in artifacts.values()}
        self.downloads = []
        self.logs = {1: ("2026-12-13T19:00:00Z " + EVIDENCE_MARKER + json.dumps(evidence["github"]) + "\n").encode(),
                     2: ("2026-12-13T19:00:00Z " + EVIDENCE_MARKER + json.dumps(evidence["stackoverflow"]) + "\n").encode()}
    def _check_repository(self):
        return self.git._check_repository()
    def _request(self, method, path, payload=None):
        return self.git._request(method, path, payload)
    def download_job_log(self, job_id):
        return self.logs[job_id]
    def download_artifact(self, artifact_id):
        self.downloads.append(artifact_id)
        return self.artifacts[artifact_id]


def test_exact_attempt_produces_a_real_recovery_bundle(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    client = Client(api, artifacts, evidence)
    result = prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
                                    source_evidence=evidence, output_root=tmp_path, clock=context["clock"], **WINDOW)
    assert set(client.downloads) == {101, 102}
    assert (result["bundle"] / "frontend/assets/data/run_manifest.json").is_file()


def test_completed_successful_attempt_reconstructs_with_real_builder(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    client = Client(api, artifacts, evidence)
    api["run"].update(status="completed", conclusion="success")
    client.attempt.update(status="completed", conclusion="success")
    result = prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
        source_evidence=evidence, output_root=tmp_path, clock=context["clock"], source_phase="reconstruct", **WINDOW)
    assert result["admission"].phase == "reconstruct"
    assert (result["bundle"] / "frontend/assets/data/run_manifest.json").is_file()


def test_reconstruction_preserves_bytes_but_uses_current_freshness(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    client = Client(api, artifacts, evidence)
    first_root, later_root, expired_root = (tmp_path / name for name in ("first", "later", "expired"))
    for root in (first_root, later_root, expired_root):
        root.mkdir()
    generated = context["clock"]()
    first = prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
        source_evidence=evidence, output_root=first_root, clock=context["clock"], **WINDOW)
    api["run"].update(status="completed", conclusion="success")
    client.attempt.update(status="completed", conclusion="success")
    later = prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
        source_evidence=evidence, output_root=later_root, clock=lambda: generated + timedelta(days=1),
        generation_time=generated, source_phase="reconstruct", **WINDOW)
    initial = {p.relative_to(first["bundle"]).as_posix(): p.read_bytes()
               for p in first["bundle"].rglob("*") if p.is_file()}
    rebuilt = {p.relative_to(later["bundle"]).as_posix(): p.read_bytes()
               for p in later["bundle"].rglob("*") if p.is_file()}
    assert initial == rebuilt
    with pytest.raises(ValueError):
        prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
            source_evidence=evidence, output_root=expired_root, clock=lambda: generated + timedelta(days=9),
            generation_time=generated, source_phase="reconstruct", **WINDOW)
    assert not (expired_root / "bundle").exists()


@pytest.mark.parametrize("defect", ["active", "run_failure", "publish_failure", "attempt_failure"])
def test_completed_reconstruction_rejects_incomplete_or_failed_attempt_before_download(source_snapshot, api,
                                                                                     tmp_path, defect):
    context, artifacts, evidence = source_snapshot
    client = Client(api, artifacts, evidence)
    if defect != "active":
        api["run"].update(status="completed", conclusion="success")
        client.attempt.update(status="completed", conclusion="success")
    if defect == "run_failure":
        api["run"]["conclusion"] = "failure"
    elif defect == "publish_failure":
        api["jobs"][4]["conclusion"] = "failure"
    elif defect == "attempt_failure":
        client.attempt["conclusion"] = "failure"
    with pytest.raises(ValueError):
        prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
            source_evidence=evidence, output_root=tmp_path, clock=context["clock"], source_phase="reconstruct", **WINDOW)
    assert not client.downloads and not (tmp_path / "bundle").exists()


@pytest.mark.parametrize("source", ["github", "stackoverflow"])
def test_failed_source_is_rejected_before_downloading(source_snapshot, api, tmp_path, source):
    context, artifacts, evidence = source_snapshot
    index = 0 if source == "github" else 1
    api["jobs"][index]["conclusion"] = "failure"
    client = Client(api, artifacts, evidence)
    with pytest.raises(ValueError, match="Required job not admitted"):
        prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
                                source_evidence=evidence, output_root=tmp_path, clock=context["clock"], **WINDOW)
    assert not client.downloads and not (tmp_path / "bundle").exists()


def test_wrong_attempt_does_not_download(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    api["run"]["run_attempt"] = 2
    client = Client(api, artifacts, evidence)
    with pytest.raises(ValueError, match="Run drift"):
        prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
                                source_evidence=evidence, output_root=tmp_path, clock=context["clock"], **WINDOW)
    assert not client.downloads


def test_changed_artifact_between_download_and_build_is_not_promoted(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    client = Client(api, artifacts, evidence)
    download = client.download_artifact
    def change(artifact_id):
        result = download(artifact_id)
        if artifact_id == 102:
            api["artifacts"][0]["digest"] = "sha256:" + "c" * 64
        return result
    client.download_artifact = change
    with pytest.raises(ValueError, match="changed during download"):
        prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
                                source_evidence=evidence, output_root=tmp_path, clock=context["clock"], **WINDOW)
    assert not (tmp_path / "bundle").exists()


@pytest.mark.parametrize("defect", ["old_run", "old_attempt", "future_attempt", "before_attempt", "bad_window",
                                   "before_job", "after_job", "job_identity"])
def test_wrong_window_or_observation_is_rejected_before_download(source_snapshot, api, tmp_path, defect):
    context, artifacts, evidence = source_snapshot
    client = Client(api, artifacts, evidence)
    window = dict(WINDOW)
    if defect == "old_run":
        api["run"]["created_at"] = "2026-12-01T00:00:00Z"
    elif defect == "old_attempt":
        client.attempt["run_started_at"] = "2026-12-07T08:16:59Z"
    elif defect == "future_attempt":
        client.attempt["run_started_at"] = "2026-12-14T01:00:00Z"
    elif defect == "before_attempt":
        evidence["github"]["summaries"][0]["updated_at_utc"] = "2026-12-13T08:59:59Z"
    elif defect == "before_job":
        api["jobs"][0]["started_at"] = "2026-12-13T11:00:00Z"
    elif defect == "after_job":
        api["jobs"][0]["completed_at"] = "2026-12-13T12:00:00Z"
    elif defect == "job_identity":
        api["jobs"][0]["head_sha"] = "d" * 40
    else:
        window["window_end_utc"] = "2026-12-15T08:17:00Z"
    with pytest.raises(ValueError):
        prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
                                source_evidence=evidence, output_root=tmp_path, clock=context["clock"], **window)
    assert not client.downloads and not (tmp_path / "bundle").exists()


def test_job_log_mismatch_rejects_evidence_before_artifact_download(source_snapshot, api, tmp_path):
    context, artifacts, evidence = source_snapshot
    client = Client(api, artifacts, evidence)
    client.logs[1] = b"2026-12-13T19:00:00Z no evidence\n"
    with pytest.raises(ValueError, match="missing or ambiguous"):
        prepare_weekly_recovery(client, EXPECTED, source_ids={"github": 101, "stackoverflow": 102},
                                source_evidence=evidence, output_root=tmp_path, clock=context["clock"], **WINDOW)
    assert not client.downloads and not (tmp_path / "bundle").exists()
