"""Exercise lost-response reconciliation using only synthetic remote state."""

import pytest

from scripts.publish_weekly_data import publish_weekly_data
from tests.test_weekly_publication_policy import BRANCH, MONDAY, SHA, pr


class Client:
    def __init__(self):
        self.branches = {}
        self.prs = []
        self.branch_calls = 0
        self.pr_calls = 0
        self.fail_branch = False
        self.fail_pr = False
        self.lose_pr_response = False

    def inventory(self):
        return {"branches": dict(self.branches), "pull_requests": list(self.prs)}

    def create_branch_if_absent(self, name, sha):
        assert name != "main" and name not in self.branches
        self.branch_calls += 1
        self.branches[name] = sha
        if self.fail_branch:
            raise OSError("lost branch response")

    def create_pull_request(self, branch, base):
        assert branch == BRANCH and base == "main"
        self.pr_calls += 1
        if self.fail_pr:
            raise OSError("creation failed")
        self.prs.append(pr())
        if self.lose_pr_response:
            raise OSError("lost PR response")


def publish(client, verify=lambda: True):
    return publish_weekly_data(client, run_started_utc=MONDAY, candidate_sha=SHA,
                               repository_id=10, verify=verify)


def test_creates_then_reuses_one_pr_without_push_to_main():
    client = Client()
    assert publish(client)["number"] == 1
    assert publish(client)["number"] == 1
    assert (client.branch_calls, client.pr_calls) == (1, 1)


def test_successful_push_failed_pr_can_be_recovered():
    client = Client()
    client.fail_pr = True
    with pytest.raises(OSError, match="creation failed"):
        publish(client)
    assert client.branches == {BRANCH: SHA} and not client.prs
    client.fail_pr = False
    assert publish(client)["number"] == 1
    assert (client.branch_calls, client.pr_calls) == (1, 2)


@pytest.mark.parametrize("attribute", ["fail_branch", "lose_pr_response"])
def test_lost_response_is_read_back_without_duplicate_write(attribute):
    client = Client()
    setattr(client, attribute, True)
    assert publish(client)["number"] == 1
    assert (client.branch_calls, client.pr_calls) == (1, 1)


def test_expired_candidate_cannot_create_or_reuse_pr():
    client = Client()
    def expired():
        raise ValueError("stale")
    with pytest.raises(ValueError, match="stale"):
        publish(client, expired)
    assert not client.branches and not client.prs


def test_other_week_pending_cannot_publish():
    client = Client()
    client.prs.append(pr(branch="data/weekly-recovery-2026-12-07"))
    with pytest.raises(ValueError, match="earlier weekly"):
        publish(client)
    assert not client.branches and not client.branch_calls


def test_false_verifier_cannot_authorize_a_branch():
    client = Client()
    with pytest.raises(ValueError, match="verification did not pass"):
        publish(client, lambda: False)
    assert not client.branches and not client.prs


def test_branch_change_before_pr_creation_is_rejected():
    client = Client()
    calls = 0
    def verify():
        nonlocal calls
        calls += 1
        if calls == 2:
            client.branches[BRANCH] = "b" * 40
        return True
    with pytest.raises(ValueError, match="another candidate"):
        publish(client, verify)
    assert not client.prs and client.pr_calls == 0


def test_branch_change_during_final_verification_is_not_success():
    client = Client()
    calls = 0
    def verify():
        nonlocal calls
        calls += 1
        if calls == 3:
            client.branches[BRANCH] = "b" * 40
        return True
    with pytest.raises(ValueError, match="differs from admitted"):
        publish(client, verify)
