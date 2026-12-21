"""Recover the original admitted candidate, not a freshly generated substitute."""

from datetime import timedelta

import pytest

from scripts import run_weekly_publish
from scripts.check_etl_run_admission import JOBS
from scripts.recover_weekly_publication import recover_weekly_publication

pytest_plugins = ["tests.test_run_weekly_publish"]
BRANCH = "data/weekly-recovery-2026-12-07"


@pytest.fixture
def interrupted(active_run, api, tmp_path):
    reader, publisher, _, context = active_run
    run_weekly_publish.main()
    publisher.prs.clear()
    api["run"].update(status="completed", conclusion="failure")
    reader.attempt.update(status="completed", conclusion="failure")
    next(j for j in api["jobs"] if j["name"] == JOBS["publish"])["conclusion"] = "failure"
    args = dict(repository="owner/repo", repository_id=10, workflow_id=20,
                base_sha="a" * 40, branch=BRANCH, output_root=tmp_path, clock=context["clock"])
    return reader, publisher, args, api


@pytest.mark.parametrize("current", [(31, 1), (30, 2), None])
def test_new_run_or_attempt_recovers_original_branch_without_replacement(interrupted, current):
    reader, publisher, args, _ = interrupted
    before = dict(publisher.branches)
    result = recover_weekly_publication(reader, publisher, current=current, **args)
    assert result["number"] == 1 and len(publisher.prs) == 1
    assert publisher.branches == before
    assert recover_weekly_publication(reader, publisher, current=current, **args) == result
    assert len(publisher.prs) == 1 and publisher.branches == before


def test_lost_pr_response_reconciles_without_duplicate(interrupted, monkeypatch):
    reader, publisher, args, _ = interrupted
    original = publisher.create_pull_request
    def lost(*a):
        original(*a)
        raise OSError("synthetic lost response")
    monkeypatch.setattr(publisher, "create_pull_request", lost)
    assert recover_weekly_publication(reader, publisher, **args)["number"] == 1
    assert len(publisher.prs) == 1


def test_failed_pr_creation_is_recovered_by_later_execution(active_run, api, tmp_path, monkeypatch):
    reader, publisher, _, context = active_run
    original = publisher.create_pull_request
    def unavailable(*args):
        raise OSError("synthetic PR creation failure")
    monkeypatch.setattr(publisher, "create_pull_request", unavailable)
    with pytest.raises(OSError):
        run_weekly_publish.main()
    branch_before = dict(publisher.branches)
    assert len(branch_before) == 1 and not publisher.prs
    api["run"].update(status="completed", conclusion="failure")
    reader.attempt.update(status="completed", conclusion="failure")
    next(j for j in api["jobs"] if j["name"] == JOBS["publish"])["conclusion"] = "failure"
    monkeypatch.setattr(publisher, "create_pull_request", original)
    result = recover_weekly_publication(reader, publisher, repository="owner/repo", repository_id=10,
        workflow_id=20, base_sha="a" * 40, branch=BRANCH, output_root=tmp_path,
        clock=context["clock"], current=(31, 1))
    assert result["number"] == 1 and len(publisher.prs) == 1
    assert publisher.branches == branch_before


def test_concurrent_reconciliation_reuses_the_winner(interrupted, monkeypatch):
    reader, publisher, args, _ = interrupted
    original = publisher.create_pull_request
    def winner(*a):
        original(*a)
        assert recover_weekly_publication(reader, publisher, **args)["number"] == 1
    monkeypatch.setattr(publisher, "create_pull_request", winner)
    assert recover_weekly_publication(reader, publisher, **args)["number"] == 1
    assert len(publisher.prs) == 1


@pytest.mark.parametrize("damage", ["expired", "next_week", "main", "commit", "tree", "artifact", "source", "closed", "merged"])
def test_unaccredited_or_ineligible_branch_never_publishes(interrupted, damage):
    reader, publisher, args, _ = interrupted
    if damage in ("expired", "next_week"):
        now = args["clock"]()
        args["clock"] = lambda: now + timedelta(days=9 if damage == "expired" else 1)
    elif damage == "main":
        publisher.main = "e" * 40
    elif damage == "commit":
        publisher.commit["message"] = "unrelated commit"
    elif damage == "tree":
        publisher.after["README.md"] = dict(publisher.after["README.md"], sha="f" * 40)
    elif damage == "artifact":
        reader.artifacts[104] += b"altered"
    elif damage == "source":
        del reader.artifacts[101]
    else:
        publisher.create_pull_request(BRANCH, "main")
        publisher.prs[0]["state"] = damage
    before = dict(publisher.branches), list(publisher.prs)
    with pytest.raises((ValueError, KeyError)):
        recover_weekly_publication(reader, publisher, **args)
    assert publisher.branches == before[0] and publisher.prs == before[1]


def test_no_existing_branch_does_not_reconstruct_or_publish(active_run, tmp_path):
    reader, publisher, _, context = active_run
    assert recover_weekly_publication(reader, publisher, repository="owner/repo", repository_id=10,
        workflow_id=20, base_sha="a" * 40, branch=BRANCH, output_root=tmp_path, clock=context["clock"]) is None
    assert not publisher.branches and not publisher.prs
