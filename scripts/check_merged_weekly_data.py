"""Fail closed before deployment of a manually merged weekly data pull request.

The caller supplies authenticated snapshots and independently admitted file
inventory. This check performs no deployment and does not authenticate inputs.
"""

import re
from copy import deepcopy

from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS

from scripts.weekly_publication_policy import weekly_branch


def check_merged_weekly_data(client, *, expected, verify):
    """Bind an approved data PR, merge commit, exact files and fresh evidence."""
    if not isinstance(expected, dict) or set(expected) != {
        "repository_id", "owner_id", "pr_number", "head_sha", "merge_sha", "run_started_utc", "files"
    }:
        raise ValueError("Invalid independent deployment expectation")
    if any(type(expected[name]) is not int or expected[name] <= 0
           for name in ("repository_id", "owner_id", "pr_number")):
        raise ValueError("Invalid expected identity")
    if any(not isinstance(expected[name], str) or not re.fullmatch(r"[0-9a-f]{40}", expected[name])
           for name in ("head_sha", "merge_sha")):
        raise ValueError("Invalid expected commit")
    expected = deepcopy(expected)
    files = expected["files"]
    if (not isinstance(files, dict)
            or set(files) not in (CORE_UI_PATHS, CORE_UI_PATHS | HISTORICAL_PATHS)):
        raise ValueError("Independent file inventory is required")
    for path, item in files.items():
        if (not isinstance(path, str) or path not in CORE_UI_PATHS | HISTORICAL_PATHS
                or "\\" in path or any(part in ("", ".", "..") for part in path.split("/"))
                or not isinstance(item, dict) or set(item) != {"sha256", "size", "mode"}
                or not isinstance(item["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
                or type(item["size"]) is not int or item["size"] < 0 or item["mode"] != "100644"):
            raise ValueError("Invalid independent file inventory")
    if not callable(verify):
        raise TypeError("Independent bundle verification is required")

    def require_snapshot():
        snapshot = deepcopy(client.merged_snapshot(expected["pr_number"]))
        if not isinstance(snapshot, dict) or set(snapshot) != {
            "repository_id", "head_repository_id", "number", "state", "merged", "merged_by_id",
            "base", "branch", "head_sha", "merge_sha", "main_sha", "files"
        }:
            raise ValueError("Invalid authenticated merge snapshot")
        snapshot_files = snapshot["files"]
        if (not isinstance(snapshot_files, dict) or set(snapshot_files) != set(files)
                or any(not isinstance(item, dict) or set(item) != {"sha256", "size", "mode"}
                       or type(item["size"]) is not int or type(item["sha256"]) is not str
                       or type(item["mode"]) is not str for item in snapshot_files.values())):
            raise ValueError("Invalid authenticated file inventory")
        identity = {
            "repository_id": expected["repository_id"], "head_repository_id": expected["repository_id"],
            "number": expected["pr_number"], "state": "closed", "merged": True,
            "merged_by_id": expected["owner_id"], "base": "main",
            "branch": weekly_branch(expected["run_started_utc"]), "head_sha": expected["head_sha"],
            "merge_sha": expected["merge_sha"], "main_sha": expected["merge_sha"], "files": files,
        }
        if any(type(snapshot[key]) is not type(value) or snapshot[key] != value for key, value in identity.items()):
            raise ValueError("Merged pull request or committed files differ from admitted identity")
        return snapshot

    first = require_snapshot()
    if verify() is not True:
        raise ValueError("Fresh independent bundle verification did not pass")
    if require_snapshot() != first:
        raise ValueError("Merged identity changed during verification")
    return {"merge_sha": expected["merge_sha"], "pr_number": expected["pr_number"]}
