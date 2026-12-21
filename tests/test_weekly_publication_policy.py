"""Exercise weekly publication reconciliation without GitHub or subprocesses."""

import pytest

from scripts.weekly_publication_policy import publication_action, weekly_branch

SHA = "a" * 40
MONDAY = "2026-12-14T08:17:00Z"
BRANCH = "data/weekly-recovery-2026-12-14"


def plan(branches=None, pull_requests=None):
    return publication_action(run_started_utc=MONDAY, candidate_sha=SHA,
                              repository_id=10, branches=branches or {}, pull_requests=pull_requests or [])


def pr(number=1, branch=BRANCH, head=SHA, state="open"):
    return {"number": number, "branch": branch, "base": "main", "head": head, "state": state,
            "head_repository_id": 10, "base_repository_id": 10}


def test_monday_and_delayed_tuesday_share_week():
    assert weekly_branch(MONDAY) == weekly_branch("2026-12-15T09:00:00Z") == BRANCH


def test_monday_before_weekly_boundary_remains_in_previous_window():
    assert weekly_branch("2026-12-14T08:16:59Z") == "data/weekly-recovery-2026-12-07"
    assert weekly_branch("2026-12-14T08:17:00Z") == BRANCH


def test_create_then_recover_failed_pr_creation():
    assert plan()["action"] == "create_branch"
    assert plan({BRANCH: SHA}) == {"action": "create_pr", "branch": BRANCH}


def test_lost_pr_creation_response_reconciles_existing_pr():
    assert plan({BRANCH: SHA}, [pr()]) == {"action": "reuse_pr", "branch": BRANCH, "number": 1}


@pytest.mark.parametrize("branches,requests", [
    ({BRANCH: "b" * 40}, []),
    ({BRANCH: SHA}, [pr(), pr(2)]),
    ({BRANCH: SHA}, [pr(state="merged")]),
    ({BRANCH: SHA}, [pr(head="b" * 40)]),
    ({}, [pr(branch="data/weekly-recovery-2026-12-07")]),
])
def test_refuses_foreign_branch_duplicates_and_pending_prior_week(branches, requests):
    with pytest.raises(ValueError):
        plan(branches, requests)


def test_no_existing_branch_can_be_mistaken_for_a_pr():
    with pytest.raises(ValueError):
        plan({}, [pr()])


def test_fork_pr_with_same_branch_and_sha_is_not_reused():
    foreign = dict(pr(), head_repository_id=11)
    with pytest.raises(ValueError, match="inventory"):
        plan({BRANCH: SHA}, [foreign])
