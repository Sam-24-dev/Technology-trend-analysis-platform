"""Verify a manually squash-merged data PR against independently admitted bytes."""

import io
import zipfile

from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS, verify_core_ui_archive
from scripts.prepare_weekly_data_commit import (
    SHA, _entries, _json, _main, _plan_delta, _verify_delta, parse_weekly_commit_message,
)
from scripts.weekly_publication_policy import weekly_branch


def check_weekly_merged_head(client, *, repository_id, owner_id, pr_number, head_sha, merge_sha, base_sha,
                             run_created_utc, producer, archive, archive_sha256, inventory, verify,
                             historical=False):
    """Require owner-merged squash, identical head/merge trees, and current evidence."""
    if (any(type(value) is not int or value <= 0 for value in (repository_id, owner_id, pr_number))
            or any(not isinstance(value, str) or not SHA.fullmatch(value) for value in (head_sha, merge_sha, base_sha))
            or head_sha == merge_sha or not callable(verify) or type(historical) is not bool):
        raise ValueError("Invalid merged weekly pull request identity")
    if verify() is not True:
        raise ValueError("Independent producer admission failed")
    verify_core_ui_archive(archive, trusted_archive_sha256=archive_sha256,
                           trusted_inventory=inventory, historical=historical)

    def snapshot():
        _main(client, merge_sha)
        pr = _json(client, "GET", "/pulls/" + str(pr_number))
        head, base, merger = pr.get("head"), pr.get("base"), pr.get("merged_by")
        if (pr.get("number") != pr_number or pr.get("state") != "closed" or pr.get("merged") is not True
                or pr.get("merge_commit_sha") != merge_sha or not isinstance(merger, dict)
                or type(merger.get("id")) is not int or merger["id"] != owner_id
                or not isinstance(head, dict) or not isinstance(base, dict)
                or head.get("sha") != head_sha or head.get("ref") != weekly_branch(run_created_utc)
                or base.get("ref") != "main"):
            raise ValueError("Merged pull request identity or authorizer differs")
        for side in (head, base):
            repo = side.get("repo")
            if not isinstance(repo, dict) or type(repo.get("id")) is not int or repo["id"] != repository_id:
                raise ValueError("Merged pull request repository differs")
        commits = [_json(client, "GET", "/git/commits/" + sha) for sha in (base_sha, head_sha, merge_sha)]
        base_commit, head_commit, merge_commit = commits
        if any(commit.get("sha") != sha for commit, sha in zip(commits, (base_sha, head_sha, merge_sha))):
            raise ValueError("Merged commit identity differs")
        for item in (head_commit, merge_commit):
            parents = item.get("parents")
            if (not isinstance(parents, list) or len(parents) != 1 or not isinstance(parents[0], dict)
                    or parents[0].get("sha") != base_sha):
                raise ValueError("Merge is not a squash of the approved base")
        if parse_weekly_commit_message(head_commit.get("message")) != producer:
            raise ValueError("Merged head producer pointer differs")
        trees = [item.get("tree") for item in commits]
        if any(not isinstance(tree, dict) or not isinstance(tree.get("sha"), str)
               or not SHA.fullmatch(tree["sha"]) for tree in trees):
            raise ValueError("Invalid merged tree identity")
        if trees[1]["sha"] != trees[2]["sha"]:
            raise ValueError("Squash merge tree differs from the approved head")
        return trees[0]["sha"], trees[1]["sha"]

    base_tree, head_tree = first = snapshot()
    paths = CORE_UI_PATHS | (HISTORICAL_PATHS if historical else frozenset())
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        contents = {path: bundle.read(path) for path in paths}
    before, after = _entries(client, base_tree), _entries(client, head_tree)
    updates, deletions = _plan_delta(client, before, paths, inventory, historical)
    _verify_delta(client, before, after, updates, deletions, contents)
    if verify() is not True or snapshot() != first:
        raise ValueError("Merged pull request or producer changed during verification")
    return {"pr_number": pr_number, "head_sha": head_sha, "merge_sha": merge_sha, "tree": head_tree}
