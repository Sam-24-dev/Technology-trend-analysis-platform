"""Admit only a manually squash-merged, exact recovery data tree."""

import json

import pytest

from scripts.check_weekly_merged_head import check_weekly_merged_head
from scripts.prepare_weekly_data_commit import prepare_weekly_data_commit
from tests.test_prepare_weekly_data_commit import BASE, COMMIT, NEW_TREE, PRODUCER
from tests.test_run_weekly_publish import Publisher

pytest_plugins = ["tests.test_prepare_weekly_data_commit"]
MERGE = "e" * 40
CREATED = "2026-12-14T09:00:00Z"


@pytest.fixture
def merged(admitted):
    client = Publisher()
    prepare_weekly_data_commit(client, base_sha=BASE, verify=lambda: True, **admitted)
    client.main = MERGE
    pr = {"number": 1, "state": "closed", "merged": True, "merged_by": {"id": 17},
          "merge_commit_sha": MERGE, "head": {"ref": "data/weekly-recovery-2026-12-14", "sha": COMMIT,
          "repo": {"id": 10}}, "base": {"ref": "main", "repo": {"id": 10}}}
    merge = {"sha": MERGE, "tree": {"sha": NEW_TREE}, "parents": [{"sha": BASE}]}
    original = client._request
    def request(method, path, payload=None):
        route = path.removeprefix(client._root)
        if route == "/pulls/1":
            return json.dumps(pr).encode(), {}
        if route == "/git/commits/" + MERGE:
            return json.dumps(merge).encode(), {}
        return original(method, path, payload)
    client._request = request
    return client, admitted, pr, merge


def check(client, admitted, **overrides):
    params = dict(repository_id=10, owner_id=17, pr_number=1, head_sha=COMMIT, merge_sha=MERGE,
                  base_sha=BASE, run_created_utc=CREATED, verify=lambda: True, **admitted)
    params.update(overrides)
    return check_weekly_merged_head(client, **params)


def test_owner_squash_merge_of_exact_data_tree_is_accepted(merged):
    client, admitted, _, _ = merged
    result = check(client, admitted)
    assert result == {"pr_number": 1, "head_sha": COMMIT, "merge_sha": MERGE, "tree": NEW_TREE}


def test_head_cannot_be_reported_as_distinct_squash_merge(merged):
    client, admitted, _, _ = merged
    with pytest.raises(ValueError, match="identity"):
        check(client, admitted, merge_sha=COMMIT)


@pytest.mark.parametrize("defect", ["wrong_merger", "unmerged", "merge_tree", "merge_parent", "head_sha",
                                    "fork", "stale", "wrong_main", "content", "producer"])
def test_wrong_merge_or_untrusted_content_is_rejected(merged, defect):
    client, admitted, pr, merge = merged
    options = {}
    if defect == "wrong_merger":
        pr["merged_by"]["id"] = 18
    elif defect == "unmerged":
        pr["merged"] = False
    elif defect == "merge_tree":
        merge["tree"]["sha"] = "f" * 40
    elif defect == "merge_parent":
        merge["parents"].append({"sha": "f" * 40})
    elif defect == "head_sha":
        pr["head"]["sha"] = "f" * 40
    elif defect == "fork":
        pr["head"]["repo"]["id"] = 11
    elif defect == "stale":
        options["verify"] = lambda: False
    elif defect == "wrong_main":
        client.main = "f" * 40
    elif defect == "content":
        client._add(client.after, "frontend/assets/data/run_manifest.json", b"{}")
    else:
        options["producer"] = dict(PRODUCER, attempt=2)
    with pytest.raises(ValueError):
        check(client, admitted, **options)
