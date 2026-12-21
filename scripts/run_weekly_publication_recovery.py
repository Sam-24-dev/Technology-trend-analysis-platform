"""Retry only an existing eligible weekly branch; never extract or replace it."""

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def main(argv=None):
    from base_etl import _reject_linked_output
    from quality.source_freshness import recovery_execution_time
    from scripts.github_weekly_client import REPOSITORY, GitHubWeeklyClient
    from scripts.prepare_weekly_data_commit import _main
    from scripts.recover_weekly_publication import recover_weekly_publication
    from scripts.run_recovery_source import _job_output_path
    from scripts.run_weekly_aggregate import _positive_env
    from scripts.weekly_publication_policy import weekly_branch
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover", action="store_true", help="Report an existing current-window branch without write credentials")
    args = parser.parse_args(argv)
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
            or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("GITHUB_EVENT_NAME") not in ("workflow_run", "schedule")):
        raise ValueError("Unexpected recovery controller context")
    repo_id = _positive_env("GITHUB_REPOSITORY_ID")
    reader = GitHubWeeklyClient(repository=REPOSITORY, repository_id=repo_id, token=os.environ.get("GITHUB_TOKEN", ""))
    base = os.environ.get("GITHUB_SHA", "")
    _main(reader, base)
    branch = weekly_branch(recovery_execution_time().isoformat().replace("+00:00", "Z"))
    snapshot = reader.inventory()
    pending = branch in snapshot["branches"]
    matching = [pr for pr in snapshot["pull_requests"] if pr.get("branch") == branch]
    if matching:
        if (len(matching) != 1 or not pending or matching[0].get("head") != snapshot["branches"][branch]
                or matching[0].get("base") != "main"
                or matching[0].get("head_repository_id") != repo_id
                or matching[0].get("base_repository_id") != repo_id
                or matching[0].get("state") not in ("open", "closed", "merged")):
            raise ValueError("Weekly publication state conflicts; inspect the existing PR")
        # An existing PR is not an interrupted creation; do not mint another token.
        pending = False
    if args.discover:
        # Discovery never authorizes the candidate. The write job rechecks all evidence.
        with _job_output_path().open("a", encoding="utf-8") as stream:
            stream.write("pending=" + ("true" if pending else "false") + "\n")
        return {"pending": pending}
    if not pending:
        return {"action": "absent"}
    writer = GitHubWeeklyClient(repository=REPOSITORY, repository_id=repo_id,
                                token=os.environ.get("TTAP_PUBLISH_TOKEN", ""))
    root = _reject_linked_output(os.environ.get("RUNNER_TEMP", "")).resolve(strict=True)
    workflow_id = reader.weekly_workflow_id()
    for attempt in range(3):
        try:
            return recover_weekly_publication(reader, writer, repository=REPOSITORY, repository_id=repo_id,
                workflow_id=workflow_id, base_sha=base, branch=branch, output_root=root)
        except OSError:
            if attempt == 2:
                raise OSError("Recovery transport failed; next scheduled check will reconcile before writing") from None
            time.sleep(10)


if __name__ == "__main__":
    main()
