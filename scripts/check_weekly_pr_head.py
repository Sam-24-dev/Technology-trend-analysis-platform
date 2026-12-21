"""Verify the exact immutable head of a weekly recovery pull request.

The caller authenticates the source artifact and its producer in ``verify``.
Repository policy must require this check for the exact head before merging.
"""

import io
import zipfile

from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS, verify_core_ui_archive
from scripts.prepare_weekly_data_commit import (
    SHA, _entries, _json, _main, _plan_delta, _verify_delta, parse_weekly_commit_message,
)
from scripts.weekly_publication_policy import publication_action


def check_weekly_pr_head(client, *, repository_id, pr_number, head_sha, base_sha, run_created_utc,
                         producer, archive, archive_sha256, inventory, verify, historical=False):
    """Recheck open PR identity, exact files and independent producer admission."""
    if (type(repository_id) is not int or repository_id <= 0 or type(pr_number) is not int or pr_number <= 0
            or not isinstance(head_sha, str) or not SHA.fullmatch(head_sha)
            or not isinstance(base_sha, str) or not SHA.fullmatch(base_sha) or not callable(verify)):
        raise ValueError("Invalid weekly pull request identity")
    if type(historical) is not bool:
        raise ValueError("Invalid historical selection")

    def pr_snapshot():
        _main(client, base_sha)
        snapshot = client.inventory()
        if not isinstance(snapshot, dict) or set(snapshot) != {"branches", "pull_requests"}:
            raise ValueError("Invalid authenticated publication snapshot")
        action = publication_action(run_started_utc=run_created_utc, candidate_sha=head_sha,
                                    repository_id=repository_id, **snapshot)
        if action.get("action") != "reuse_pr" or action.get("number") != pr_number:
            raise ValueError("Weekly pull request head is not the admitted candidate")
        return action

    if verify() is not True:
        raise ValueError("Independent producer admission failed")
    verify_core_ui_archive(archive, trusted_archive_sha256=archive_sha256,
                           trusted_inventory=inventory, historical=historical)
    first = pr_snapshot()
    tree = check_weekly_commit(client, head_sha=head_sha, base_sha=base_sha, producer=producer,
        archive=archive, archive_sha256=archive_sha256, inventory=inventory, historical=historical)
    if verify() is not True or pr_snapshot() != first:
        raise ValueError("Weekly producer or pull request changed during verification")
    return {"pr_number": pr_number, "head_sha": head_sha, "base_sha": base_sha, "tree": tree}


def check_weekly_commit(client, *, head_sha, base_sha, producer, archive, archive_sha256,
                        inventory, historical=False):
    """Read back the complete immutable candidate even before its PR exists."""
    _main(client, base_sha)
    verify_core_ui_archive(archive, trusted_archive_sha256=archive_sha256,
                           trusted_inventory=inventory, historical=historical)
    base = _json(client, "GET", "/git/commits/" + base_sha)
    head = _json(client, "GET", "/git/commits/" + head_sha)
    base_tree, head_tree, parents = base.get("tree"), head.get("tree"), head.get("parents")
    if (base.get("sha") != base_sha or head.get("sha") != head_sha
            or not isinstance(base_tree, dict) or not isinstance(head_tree, dict)
            or not isinstance(base_tree.get("sha"), str) or not SHA.fullmatch(base_tree["sha"])
            or not isinstance(head_tree.get("sha"), str) or not SHA.fullmatch(head_tree["sha"])
            or not isinstance(parents, list) or len(parents) != 1 or not isinstance(parents[0], dict)
            or parents[0].get("sha") != base_sha or parse_weekly_commit_message(head.get("message")) != producer):
        raise ValueError("Weekly commit identity differs from its authenticated producer")
    paths = CORE_UI_PATHS | (HISTORICAL_PATHS if historical else frozenset())
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        contents = {path: bundle.read(path) for path in paths}
    before, after = _entries(client, base_tree["sha"]), _entries(client, head_tree["sha"])
    updates, deletions = _plan_delta(client, before, paths, inventory, historical)
    _verify_delta(client, before, after, updates, deletions, contents)
    return head_tree["sha"]
