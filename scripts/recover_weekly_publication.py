"""Reconcile an interrupted weekly publication without creating a new candidate."""

import tempfile
from pathlib import Path

from quality.source_freshness import recovery_execution_time
from scripts.check_etl_run_admission import Expected
from scripts.check_weekly_pr_head import check_weekly_commit
from scripts.check_weekly_recovery_bundle import check_weekly_recovery_bundle
from scripts.prepare_weekly_data_commit import SHA, _json, _main, parse_weekly_commit_message
from scripts.publish_weekly_data import publish_weekly_data
from scripts.weekly_publication_policy import publication_action, weekly_branch


def recover_weekly_publication(reader, publisher, *, repository, repository_id, workflow_id,
                               base_sha, branch, output_root, clock=None, current=None):
    """Pointers discover evidence; only authenticated reconstruction admits it."""
    from scripts.reconstruct_completed_recovery import reconstruct_completed_recovery
    snapshot = publisher.inventory()
    if not isinstance(snapshot, dict) or set(snapshot) != {"branches", "pull_requests"}:
        raise ValueError("Invalid publication recovery inventory")
    branches, prs = snapshot["branches"], snapshot["pull_requests"]
    if not isinstance(branches, dict) or not isinstance(prs, list):
        raise ValueError("Invalid publication recovery inventory")
    head = branches.get(branch)
    if head is None:
        if any(pr.get("branch") == branch for pr in prs):
            raise ValueError("Weekly PR has no matching branch; inspect it before retrying")
        return None
    if not isinstance(head, str) or not SHA.fullmatch(head):
        raise ValueError("Invalid existing weekly head")
    commit = _json(publisher, "GET", "/git/commits/" + head)
    producer = parse_weekly_commit_message(commit.get("message"))
    parents = commit.get("parents")
    if (commit.get("sha") != head or producer["workflow_id"] != workflow_id
            or not isinstance(parents, list) or len(parents) != 1
            or not isinstance(parents[0], dict) or parents[0].get("sha") != base_sha):
        raise ValueError("Existing weekly candidate differs from trusted main or workflow")
    _main(publisher, base_sha)
    if current == (producer["run_id"], producer["attempt"]):
        # The active attempt follows its normal, independently admitted path.
        return None
    expected = Expected(repository, repository_id, workflow_id, base_sha,
                        producer["run_id"], producer["attempt"])
    root = Path(tempfile.mkdtemp(prefix="weekly-recover-", dir=output_root))
    admitted = reconstruct_completed_recovery(reader, expected, artifact_id=producer["artifact_id"],
                                               output_root=root, clock=clock, recovery=True)
    now = recovery_execution_time(clock)
    if weekly_branch(admitted["created_utc"]) != branch or weekly_branch(now.isoformat().replace("+00:00", "Z")) != branch:
        raise ValueError("Existing candidate belongs to another weekly window")
    publication_action(run_started_utc=admitted["created_utc"], candidate_sha=head,
                       repository_id=repository_id, **snapshot)

    def verify():
        check_weekly_recovery_bundle(reader.transport, expected, artifact_id=producer["artifact_id"],
            archive=admitted["archive"], trusted_inventory=admitted["inventory"],
            trusted_summaries=admitted["summaries"], window_start_utc=admitted["window_start_utc"],
            window_end_utc=admitted["window_end_utc"], clock=clock, phase="recover",
            trusted_historical_archive=admitted["historical_archive"])
        check_weekly_commit(publisher, head_sha=head, base_sha=base_sha, producer=producer,
            archive=admitted["archive"], archive_sha256=admitted["archive_sha256"],
            inventory=admitted["inventory"], historical=admitted["historical_archive"] is not None)
        return True

    return publish_weekly_data(publisher, run_started_utc=admitted["created_utc"], candidate_sha=head,
                               repository_id=repository_id, verify=verify)
