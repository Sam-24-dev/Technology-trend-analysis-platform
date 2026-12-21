"""Run the PR-head gate against completed synthetic producer evidence."""

import hashlib
import io
import json
import zipfile
from datetime import timedelta

import pytest

from scripts import run_weekly_pr_admission as runner
from scripts.prepare_weekly_data_commit import prepare_weekly_data_commit
from tests.test_prepare_weekly_data_commit import BASE, COMMIT, PRODUCER
from tests.test_etl_run_admission import EXPECTED

pytest_plugins = ["tests.test_run_weekly_publish"]


@pytest.fixture
def pr_context(active_run, api, tmp_path, monkeypatch):
    return _pr_context(active_run, api, tmp_path, monkeypatch, historical=False)


@pytest.fixture
def historical_pr_context(active_historical, api, tmp_path, monkeypatch):
    return _pr_context(active_historical, api, tmp_path, monkeypatch, historical=True)


def _pr_context(active, api, tmp_path, monkeypatch, *, historical):
    reader, publisher, _, context = active
    archive = reader.artifacts[104]
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        inventory = {name: {"size": len(bundle.read(name)), "sha256": hashlib.sha256(bundle.read(name)).hexdigest()}
                     for name in bundle.namelist()}
    prepare_weekly_data_commit(publisher, base_sha=BASE, archive=archive,
        archive_sha256=hashlib.sha256(archive).hexdigest(), inventory=inventory, producer=PRODUCER,
        verify=lambda: True, historical=historical)
    branch = "data/weekly-recovery-2026-12-07"
    publisher.create_branch_if_absent(branch, COMMIT)
    publisher.create_pull_request(branch, "main")
    api["run"].update(status="completed", conclusion="success")
    reader.attempt.update(status="completed", conclusion="success")
    publisher.transport = reader.transport
    publisher.download_artifact = reader.download_artifact
    publisher.download_job_log = reader.download_job_log
    publisher.weekly_workflow_id = lambda: 20
    event = {"number": 1, "pull_request": {"head": {"sha": COMMIT, "ref": branch, "repo": {"id": 10}},
             "base": {"sha": BASE, "ref": "main", "repo": {"id": 10}}}}
    event_path = tmp_path / "event.json"
    event_path.write_text(json.dumps(event), encoding="utf-8")
    for key, value in {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "owner/repo",
                       "GITHUB_REPOSITORY_ID": "10", "GITHUB_EVENT_NAME": "pull_request_target",
                       "GITHUB_EVENT_PATH": str(event_path), "RUNNER_TEMP": str(tmp_path),
                       "GITHUB_TOKEN": "synthetic"}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(runner, "REPOSITORY", "owner/repo")
    monkeypatch.setattr(runner, "GitHubWeeklyClient", lambda **kwargs: publisher)
    now = {"clock": context["clock"]}
    reconstruct = runner.reconstruct_completed_recovery
    check = runner.check_weekly_recovery_bundle
    monkeypatch.setattr(runner, "reconstruct_completed_recovery",
                        lambda *args, **kwargs: reconstruct(*args, clock=now["clock"], **kwargs))
    monkeypatch.setattr(runner, "check_weekly_recovery_bundle",
                        lambda *args, **kwargs: check(*args, clock=now["clock"], **kwargs))
    publisher.calls.clear()
    return publisher, reader, event, event_path, now, context


def test_completed_run_admits_exact_open_pr_without_writes(pr_context):
    client, _, _, _, _, _ = pr_context
    assert runner.main()["head_sha"] == COMMIT
    assert not any(method == "POST" for method, _ in client.calls)


def test_historical_run_admits_exact_open_pr_without_writes(historical_pr_context):
    client, _, _, _, _, _ = historical_pr_context
    assert runner.main()["head_sha"] == COMMIT
    assert not any(method == "POST" for method, _ in client.calls)


def test_wait_for_producer_in_progress_then_success(pr_context, api):
    client, _, _, _, _, _ = pr_context
    api["run"].update(status="in_progress", conclusion=None)
    waits = []
    def sleep(seconds):
        waits.append(seconds)
        api["run"].update(status="completed", conclusion="success")
    result = runner._wait_for_completed_producer(client, EXPECTED, monotonic=lambda: 0, sleep=sleep)
    assert result["conclusion"] == "success" and waits == [10]


@pytest.mark.parametrize("defect", ["cancelled", "wrong_sha", "timeout"])
def test_wait_for_producer_fails_closed(pr_context, api, defect):
    client, _, _, _, _, _ = pr_context
    api["run"].update(status="in_progress", conclusion=None)
    if defect == "cancelled":
        api["run"].update(status="completed", conclusion="cancelled")
    elif defect == "wrong_sha":
        api["run"]["head_sha"] = "e" * 40
    with pytest.raises(ValueError):
        runner._wait_for_completed_producer(client, EXPECTED, monotonic=lambda: 0, sleep=lambda _: None, timeout=0)


@pytest.mark.parametrize("conclusion", ["success", "failure"])
def test_publish_result_requires_matching_exact_head(pr_context, monkeypatch, conclusion):
    client, _, _, _, _, _ = pr_context
    calls = []
    def post(instance, method, path, payload=None):
        assert instance is client and method == "POST" and path == "/check-runs"
        calls.append(payload)
        return {"id": 99, "head_sha": payload["head_sha"], "status": "completed", "conclusion": conclusion}
    monkeypatch.setattr(runner, "_json", post)
    runner.publish_result(client, COMMIT, conclusion)
    assert calls[0]["head_sha"] == COMMIT and calls[0]["conclusion"] == conclusion


def test_run_and_publish_sanitizes_failure_and_never_publishes_success(pr_context, monkeypatch):
    client, _, _, _, _, _ = pr_context
    published = []
    def fail():
        raise ValueError("sensitive detail")
    monkeypatch.setattr(runner, "main", fail)
    monkeypatch.setattr(runner, "publish_result", lambda *args: published.append(args))
    with pytest.raises(ValueError, match="^Weekly recovery admission failed$"):
        runner.run_and_publish()
    assert published == [(client, COMMIT, "failure")]


@pytest.mark.parametrize("defect", ["fork", "head_drift", "branch_drift", "closed", "pr_number"])
def test_untrusted_or_stale_event_cannot_publish_even_failure(pr_context, monkeypatch, defect):
    client, _, event, event_path, _, _ = pr_context
    published = []
    if defect == "fork":
        event["pull_request"]["head"]["repo"]["id"] = 11
    elif defect == "head_drift":
        client.branches["data/weekly-recovery-2026-12-07"] = "e" * 40
    elif defect == "branch_drift":
        event["pull_request"]["head"]["ref"] = "data/weekly-recovery-2026-12-14"
    elif defect == "closed":
        client.prs[0]["state"] = "closed"
    else:
        event["number"] = 2
    event_path.write_text(json.dumps(event), encoding="utf-8")
    monkeypatch.setattr(runner, "main", lambda: (_ for _ in ()).throw(ValueError("rejected")))
    monkeypatch.setattr(runner, "publish_result", lambda *args: published.append(args))
    with pytest.raises(ValueError):
        runner.run_and_publish()
    assert published == []


def test_run_and_publish_requires_same_head(pr_context, monkeypatch):
    client, _, _, _, _, _ = pr_context
    published = []
    monkeypatch.setattr(runner, "main", lambda: {"head_sha": "e" * 40})
    monkeypatch.setattr(runner, "publish_result", lambda *args: published.append(args))
    with pytest.raises(ValueError, match="admission failed"):
        runner.run_and_publish()
    assert published == [(client, COMMIT, "failure")]


def test_run_and_publish_rejects_main_drift_before_success(pr_context, monkeypatch):
    client, _, _, _, _, _ = pr_context
    published = []
    def stale_success():
        client.main = "e" * 40
        return {"head_sha": COMMIT}
    monkeypatch.setattr(runner, "main", stale_success)
    monkeypatch.setattr(runner, "publish_result", lambda *args: published.append(args))
    with pytest.raises(ValueError):
        runner.run_and_publish()
    assert published == []


@pytest.mark.parametrize("defect", ["head_drift", "fork", "expired", "source_log", "failed_run"])
def test_invalid_pr_or_producer_is_rejected(pr_context, api, defect):
    client, reader, event, event_path, now, context = pr_context
    if defect == "head_drift":
        client.branches["data/weekly-recovery-2026-12-07"] = "e" * 40
    elif defect == "fork":
        event["pull_request"]["head"]["repo"]["id"] = 11
        event_path.write_text(json.dumps(event), encoding="utf-8")
    elif defect == "expired":
        now["clock"] = lambda: context["clock"]() + timedelta(days=9)
    elif defect == "source_log":
        reader.logs[1] = b"2026-12-13T19:00:00Z missing evidence\n"
    else:
        api["run"]["conclusion"] = "failure"
    with pytest.raises(ValueError):
        runner.main()
    assert not any(method == "POST" for method, _ in client.calls)
