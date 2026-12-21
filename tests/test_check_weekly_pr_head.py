"""Check immutable PR head against a real synthetic recovery bundle."""

import pytest

from scripts.check_weekly_pr_head import check_weekly_pr_head
from scripts.prepare_weekly_data_commit import prepare_weekly_data_commit
from tests.test_prepare_weekly_data_commit import BASE, COMMIT, PRODUCER
from tests.test_run_weekly_publish import Publisher

pytest_plugins = ["tests.test_prepare_weekly_data_commit"]
CREATED = "2026-12-14T09:00:00Z"
BRANCH = "data/weekly-recovery-2026-12-14"


@pytest.fixture
def candidate(admitted):
    client = Publisher()
    prepare_weekly_data_commit(client, base_sha=BASE, verify=lambda: True, **admitted)
    client.create_branch_if_absent(BRANCH, COMMIT)
    client.create_pull_request(BRANCH, "main")
    client.calls.clear()
    return client, admitted


def check(client, admitted, **overrides):
    params = dict(repository_id=10, pr_number=1, head_sha=COMMIT, base_sha=BASE, run_created_utc=CREATED,
                  verify=lambda: True, **admitted)
    params.update(overrides)
    return check_weekly_pr_head(client, **params)


def test_admitted_exact_head_is_verified_without_writes(candidate):
    client, admitted = candidate
    result = check(client, admitted)
    assert result["head_sha"] == COMMIT and result["pr_number"] == 1
    assert not any(method == "POST" for method, _ in client.calls)


@pytest.mark.parametrize("defect", ["branch", "pr_head", "repository", "commit_parent", "pointer",
                                    "data", "unexpected", "main", "expired"])
def test_wrong_head_or_evidence_is_rejected(candidate, defect):
    client, admitted = candidate
    overrides = {}
    if defect == "branch":
        client.branches[BRANCH] = "e" * 40
    elif defect == "pr_head":
        client.prs[0]["head"] = "e" * 40
    elif defect == "repository":
        client.prs[0]["head_repository_id"] = 11
    elif defect == "commit_parent":
        client.commit["parents"] = [{"sha": "e" * 40}]
    elif defect == "pointer":
        client.commit["message"] += "\nTTAP-run_id: 99"
    elif defect == "data":
        client._add(client.after, "frontend/assets/data/run_manifest.json", b"{}")
    elif defect == "unexpected":
        client._add(client.after, "unrelated.txt", b"bad")
    elif defect == "main":
        client.main = "e" * 40
    else:
        overrides["verify"] = lambda: False
    with pytest.raises(ValueError):
        check(client, admitted, **overrides)
    assert not any(method == "POST" for method, _ in client.calls)


def test_pr_head_change_during_check_is_rejected(candidate):
    client, admitted = candidate
    snapshots = 0
    original = client.inventory
    def inventory():
        nonlocal snapshots
        snapshots += 1
        if snapshots == 2:
            client.branches[BRANCH] = "e" * 40
        return original()
    client.inventory = inventory
    with pytest.raises(ValueError):
        check(client, admitted)
    assert snapshots == 2 and PRODUCER["attempt"] == 1
