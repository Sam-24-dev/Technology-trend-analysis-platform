"""Plan idempotent weekly data publication from independently read remote state.

This module performs no GitHub writes and does not itself admit bundle content.
"""

import re
from datetime import time, timedelta

from quality.source_freshness import parse_recovery_utc

BRANCH_PREFIX = "data/weekly-recovery-"
SHA = re.compile(r"[0-9a-f]{40}")


def weekly_branch(run_started_utc):
    """Use the UTC Monday containing the run, including Tuesday delayed starts."""
    started = parse_recovery_utc(run_started_utc)
    monday = started.date() - timedelta(days=started.weekday())
    if started.weekday() == 0 and started.time().replace(tzinfo=None) < time(8, 17):
        monday -= timedelta(days=7)
    return BRANCH_PREFIX + monday.isoformat()


def publication_action(*, run_started_utc, candidate_sha, repository_id, branches, pull_requests):
    """Return a safe next action; caller authenticates state and admitted candidate.

    `branches` maps every existing weekly branch to its exact head SHA.
    `pull_requests` includes all matching open and closed historical PRs.
    A caller must re-read remote state after any failed or uncertain write.
    """
    if not isinstance(candidate_sha, str) or not SHA.fullmatch(candidate_sha):
        raise ValueError("Invalid candidate commit identity")
    if type(repository_id) is not int or repository_id <= 0:
        raise ValueError("Invalid expected repository identity")
    if not isinstance(branches, dict) or not isinstance(pull_requests, list):
        raise TypeError("Invalid remote publication inventory")
    branch = weekly_branch(run_started_utc)
    for name, head in branches.items():
        if (not isinstance(name, str) or not name.startswith(BRANCH_PREFIX)
                or not isinstance(head, str) or not SHA.fullmatch(head)):
            raise ValueError("Invalid weekly branch inventory")
    seen = set()
    matching = []
    for pr in pull_requests:
        if (not isinstance(pr, dict) or set(pr) != {"number", "branch", "base", "head", "state",
                                                  "head_repository_id", "base_repository_id"}
                or type(pr["number"]) is not int or pr["number"] <= 0
                or type(pr["head_repository_id"]) is not int or pr["head_repository_id"] != repository_id
                or type(pr["base_repository_id"]) is not int or pr["base_repository_id"] != repository_id
                or not isinstance(pr["branch"], str) or not pr["branch"].startswith(BRANCH_PREFIX)
                or pr["base"] != "main" or not isinstance(pr["head"], str)
                or not SHA.fullmatch(pr["head"]) or pr["state"] not in ("open", "closed", "merged")
                or pr["number"] in seen):
            raise ValueError("Invalid weekly pull request inventory")
        seen.add(pr["number"])
        if pr["state"] == "open" and pr["branch"] != branch:
            raise ValueError("An earlier weekly data PR remains open")
        if pr["branch"] == branch:
            matching.append(pr)
    if len(matching) > 1:
        raise ValueError("Duplicate pull requests for weekly branch")
    remote_head = branches.get(branch)
    if matching:
        pr = matching[0]
        if pr["state"] != "open" or remote_head != candidate_sha or pr["head"] != candidate_sha:
            raise ValueError("Weekly pull request or branch differs from admitted candidate")
        return {"action": "reuse_pr", "branch": branch, "number": pr["number"]}
    if remote_head is None:
        return {"action": "create_branch", "branch": branch}
    if remote_head != candidate_sha:
        raise ValueError("Weekly branch belongs to another candidate")
    return {"action": "create_pr", "branch": branch}
