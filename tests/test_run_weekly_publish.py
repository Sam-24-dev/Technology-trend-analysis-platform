"""Exercise active-run recovery publication with synthetic transport only."""

import json
from datetime import timedelta

import pytest

from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS
from scripts import run_weekly_publish as runner
from scripts.build_admitted_weekly_bundle import build_admitted_weekly_bundle
from tests.test_etl_run_admission import EXPECTED
from tests.test_community_recovery_manifest import archive as historical_fixture
from tests.test_prepare_weekly_data_commit import FakeClient, pack
from tests.test_prepare_weekly_recovery import Client

pytest_plugins = ["tests.test_build_admitted_weekly_bundle"]


class Publisher(FakeClient):
    def __init__(self):
        super().__init__()
        self.branches, self.prs = {}, []

    def inventory(self):
        return {"branches": dict(self.branches), "pull_requests": list(self.prs)}

    def create_branch_if_absent(self, branch, sha):
        assert branch not in self.branches
        self.branches[branch] = sha

    def create_pull_request(self, branch, base):
        self.prs.append({"number": 1, "branch": branch, "base": base, "head": self.branches[branch],
                         "state": "open", "head_repository_id": 10, "base_repository_id": 10})


@pytest.fixture
def active_run(source_snapshot, api, tmp_path, monkeypatch):
    context, artifacts, evidence = source_snapshot
    reader = Client(api, artifacts, evidence)
    reader.weekly_workflow_id = lambda: 20
    aggregate = tmp_path / "aggregate"
    build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
        source_evidence=evidence, destination=aggregate, output_root=tmp_path, clock=context["clock"])
    packed = pack(aggregate, CORE_UI_PATHS)
    reader.artifacts[104] = packed["archive"]
    next(item for item in api["artifacts"] if item["id"] == 104)["digest"] = "sha256:" + packed["archive_sha256"]
    publisher = Publisher()
    values = {
        "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "owner/repo", "GITHUB_REF": "refs/heads/main",
        "GITHUB_REPOSITORY_ID": "10", "GITHUB_RUN_ID": "30", "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_SHA": "a" * 40, "GITHUB_TOKEN": "synthetic-reader", "TTAP_PUBLISH_TOKEN": "synthetic-publisher",
        "RUNNER_TEMP": str(tmp_path), "TTAP_AGGREGATE_ARTIFACT_ID": "104",
        "TTAP_GITHUB_SOURCE_ARTIFACT_ID": "101", "TTAP_STACKOVERFLOW_SOURCE_ARTIFACT_ID": "102",
        "TTAP_GITHUB_RECOVERY_EVIDENCE": json.dumps(evidence["github"]),
        "TTAP_STACKOVERFLOW_RECOVERY_EVIDENCE": json.dumps(evidence["stackoverflow"]),
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(runner, "REPOSITORY", "owner/repo")
    monkeypatch.setattr(runner, "GitHubWeeklyClient",
                        lambda **kwargs: reader if kwargs["token"] == "synthetic-reader" else publisher)
    real_history = runner.load_base_historical
    monkeypatch.setattr(runner, "load_base_historical",
                        lambda *args, **kwargs: real_history(*args, clock=context["clock"], **kwargs))
    real_prepare = runner.prepare_weekly_recovery
    monkeypatch.setattr(runner, "prepare_weekly_recovery",
                        lambda *args, **kwargs: real_prepare(*args, clock=context["clock"], **kwargs))
    real_check = runner.check_weekly_recovery_bundle
    now = {"clock": context["clock"]}
    monkeypatch.setattr(runner, "check_weekly_recovery_bundle",
                        lambda *args, **kwargs: real_check(*args, clock=now["clock"], **kwargs))
    return reader, publisher, now, context


@pytest.fixture
def active_historical(active_run, source_snapshot, api, tmp_path):
    reader, publisher, now, context = active_run
    _, artifacts, evidence = source_snapshot
    history = tmp_path / "reviewed-history"
    history.mkdir()
    proof, frozen = historical_fixture(history)
    for path, data in frozen.items():
        name = path.relative_to(history).as_posix()
        reader.git._add(reader.git.before, name, data)
        publisher._add(publisher.before, name, data)
    aggregate = tmp_path / "historical-aggregate"
    build_admitted_weekly_bundle(api["transport"], EXPECTED, source_artifacts=artifacts,
        source_evidence=evidence, destination=aggregate, output_root=tmp_path, clock=context["clock"],
        historical_root=history, historical_archive=proof)
    packed = pack(aggregate, CORE_UI_PATHS | HISTORICAL_PATHS)
    reader.artifacts[104] = packed["archive"]
    next(item for item in api["artifacts"] if item["id"] == 104)["digest"] = "sha256:" + packed["archive_sha256"]
    return reader, publisher, now, context


def test_real_bundle_is_rebuilt_admitted_and_published_once(active_run):
    reader, publisher, _, _ = active_run
    result = runner.main()
    assert result == {"action": "reuse_pr", "branch": "data/weekly-recovery-2026-12-07", "number": 1}
    assert runner.main() == result
    assert len(publisher.prs) == len(publisher.branches) == 1
    assert publisher.commit["parents"][0]["sha"] == "a" * 40
    assert 104 in reader.downloads and {101, 102}.issubset(set(reader.downloads))
    assert not any(path == "/git/refs/heads/main" for _, path in publisher.calls)


def test_historical_bundle_is_rebuilt_and_published_from_trusted_base(active_historical):
    _, publisher, _, _ = active_historical
    result = runner.main()
    assert result["number"] == 1 and len(publisher.prs) == len(publisher.branches) == 1
    entry = publisher.after["frontend/assets/data/run_manifest.json"]
    manifest = json.loads(publisher.blobs[entry["sha"]])
    assert manifest["community_status"] == "historical"
    assert {row["updated_at_utc"] for row in manifest["historical_datasets"]} == {"2026-11-16T03:00:00Z"}
    assert manifest["trend_score_status"] == "blocked_recovery"


def test_corrupt_base_history_never_creates_data_branch(active_historical):
    reader, publisher, _, _ = active_historical
    reader.git._add(reader.git.before, "frontend/assets/data/reddit_interseccion_history.json", b"invalid")
    with pytest.raises(ValueError):
        runner.main()
    assert not publisher.branches and not publisher.prs


@pytest.mark.parametrize("defect", ["aggregate", "source_log", "expired", "wrong_ref"])
def test_invalid_run_never_creates_data_branch(active_run, monkeypatch, defect):
    reader, publisher, now, context = active_run
    if defect == "aggregate":
        reader.artifacts[104] += b"tampered"
    elif defect == "source_log":
        reader.logs[1] = b"2026-12-13T19:00:00Z missing evidence\n"
    elif defect == "expired":
        now["clock"] = lambda: context["clock"]() + timedelta(days=9)
    else:
        monkeypatch.setenv("GITHUB_REF", "refs/heads/other")
    with pytest.raises(ValueError):
        runner.main()
    assert not publisher.branches and not publisher.prs


def test_asset_policy_failure_never_creates_data_branch(active_run, monkeypatch):
    _, publisher, _, _ = active_run
    def fail(**kwargs):
        raise ValueError("synthetic asset policy failure")
    monkeypatch.setattr(runner, "enforce_recovery_asset_policy", fail)
    with pytest.raises(ValueError, match="synthetic asset policy failure"):
        runner.main()
    assert not publisher.branches and not publisher.prs
