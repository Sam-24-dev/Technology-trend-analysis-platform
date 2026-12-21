"""Revalidate a weekly PR head using completed-run GitHub provenance."""

import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def _load_dependencies():
    from base_etl import _reject_linked_output
    from scripts.check_etl_run_admission import Expected, _get, _unique
    from scripts.check_weekly_pr_head import check_weekly_pr_head
    from scripts.check_weekly_recovery_bundle import check_weekly_recovery_bundle
    from scripts.github_weekly_client import REPOSITORY, GitHubWeeklyClient
    from scripts.prepare_weekly_data_commit import SHA, _json, _main, parse_weekly_commit_message
    from scripts.reconstruct_completed_recovery import reconstruct_completed_recovery
    from scripts.run_weekly_aggregate import _positive_env
    return (_reject_linked_output, Expected, _get, _unique, check_weekly_pr_head, check_weekly_recovery_bundle,
            REPOSITORY, GitHubWeeklyClient, SHA, _json, _main, parse_weekly_commit_message,
            reconstruct_completed_recovery, _positive_env)


(_reject_linked_output, Expected, _get, _unique, check_weekly_pr_head, check_weekly_recovery_bundle,
 REPOSITORY, GitHubWeeklyClient, SHA, _json, _main, parse_weekly_commit_message,
 reconstruct_completed_recovery, _positive_env) = _load_dependencies()


def _event():
    temp = _reject_linked_output(os.environ.get("RUNNER_TEMP", "")).resolve(strict=True)
    path = _reject_linked_output(os.environ.get("GITHUB_EVENT_PATH", "")).resolve(strict=True)
    if not temp.is_dir() or not path.is_file() or not path.is_relative_to(temp) or path.stat().st_size > 1024 * 1024:
        raise ValueError("Invalid runner event path")
    try:
        event = json.loads(path.read_bytes(), object_pairs_hook=_unique,
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid JSON constant")))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid pull request event") from exc
    if not isinstance(event, dict):
        raise ValueError("Invalid pull request event")
    return event


def _wait_for_completed_producer(client, expected, *, monotonic=time.monotonic, sleep=time.sleep, timeout=600,
                                 allow_publication_failure=False):
    """Wait for the publisher job to finish without accepting an identity change."""
    deadline = monotonic() + timeout
    path = f"/repos/{expected.repository}/actions/runs/{expected.run_id}"
    if allow_publication_failure:
        path += f"/attempts/{expected.attempt}"
    while True:
        run, _ = _get(client.transport, path)
        identity = {"id": expected.run_id, "run_attempt": expected.attempt, "workflow_id": expected.workflow_id,
                    "head_sha": expected.sha, "head_branch": expected.branch, "path": expected.path}
        if any(type(run.get(key)) is not type(value) or run[key] != value for key, value in identity.items()):
            raise ValueError("Producer identity changed while waiting")
        for key in ("repository", "head_repository"):
            repo = run.get(key)
            if (not isinstance(repo, dict) or type(repo.get("id")) is not int
                    or repo["id"] != expected.repository_id or repo.get("full_name") != expected.repository):
                raise ValueError("Producer repository changed while waiting")
        state = run.get("status"), run.get("conclusion")
        if state == ("completed", "success"):
            return run
        if allow_publication_failure and state[0] == "completed" and state[1] in ("failure", "cancelled", "timed_out"):
            # This is not admission; exact job/attempt validation follows.
            return run
        if state != ("in_progress", None) or monotonic() >= deadline:
            raise ValueError("Producer did not complete successfully within the allowed time")
        sleep(min(10, max(0, deadline - monotonic())))


def main():
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
            or os.environ.get("GITHUB_EVENT_NAME") != "pull_request_target"):
        raise ValueError("Unexpected pull request runner context")
    repository_id = _positive_env("GITHUB_REPOSITORY_ID")
    event = _event()
    pr = event.get("pull_request")
    if not isinstance(pr, dict) or type(event.get("number")) is not int or event["number"] <= 0:
        raise ValueError("Invalid pull request event identity")
    head, base = pr.get("head"), pr.get("base")
    if (not isinstance(head, dict) or not isinstance(base, dict) or base.get("ref") != "main"
            or not isinstance(head.get("sha"), str) or not SHA.fullmatch(head["sha"])
            or not isinstance(base.get("sha"), str) or not SHA.fullmatch(base["sha"])):
        raise ValueError("Invalid pull request event refs")
    for part in (head, base):
        repo = part.get("repo")
        if not isinstance(repo, dict) or type(repo.get("id")) is not int or repo["id"] != repository_id:
            raise ValueError("Pull request event repository differs")
    client = GitHubWeeklyClient(repository=REPOSITORY, repository_id=repository_id,
                                token=os.environ.get("GITHUB_TOKEN", ""))
    head_commit = _json(client, "GET", "/git/commits/" + head["sha"])
    if head_commit.get("sha") != head["sha"]:
        raise ValueError("Pull request commit identity differs")
    producer = parse_weekly_commit_message(head_commit.get("message"))
    workflow_id = client.weekly_workflow_id()
    if workflow_id != producer["workflow_id"]:
        raise ValueError("Producer workflow identity differs")
    expected = Expected(REPOSITORY, repository_id, workflow_id, base["sha"], producer["run_id"], producer["attempt"])
    run = _wait_for_completed_producer(client, expected, allow_publication_failure=True)
    runner_temp = _reject_linked_output(os.environ.get("RUNNER_TEMP", "")).resolve(strict=True)
    temporary = Path(tempfile.mkdtemp(prefix="ttap-pr-admission-", dir=runner_temp))
    admitted = reconstruct_completed_recovery(client, expected, artifact_id=producer["artifact_id"],
                                              output_root=temporary, recovery=True)

    def verify():
        check_weekly_recovery_bundle(client.transport, expected, artifact_id=producer["artifact_id"],
            archive=admitted["archive"], trusted_inventory=admitted["inventory"],
            trusted_summaries=admitted["summaries"], window_start_utc=admitted["window_start_utc"],
            window_end_utc=admitted["window_end_utc"], phase="recover",
            trusted_historical_archive=admitted["historical_archive"])
        return True

    return check_weekly_pr_head(client, repository_id=repository_id, pr_number=event["number"],
        head_sha=head["sha"], base_sha=base["sha"], run_created_utc=run.get("created_at"), producer=producer,
        archive=admitted["archive"], archive_sha256=admitted["archive_sha256"], inventory=admitted["inventory"],
        verify=verify, historical=admitted["historical_archive"] is not None)


def publish_result(client, head_sha, conclusion):
    """Bind a completed admission result to the exact immutable pull request head."""
    if not isinstance(head_sha, str) or not SHA.fullmatch(head_sha) or conclusion not in ("success", "failure"):
        raise ValueError("Invalid admission check identity")
    client._check_repository()
    payload = {"name": "Weekly recovery admission", "head_sha": head_sha, "status": "completed",
               "conclusion": conclusion, "output": {"title": "Weekly recovery admission",
               "summary": "Weekly recovery admission " + conclusion + "."}}
    result = _json(client, "POST", "/check-runs", payload)
    if (type(result.get("id")) is not int or result["id"] <= 0 or result.get("head_sha") != head_sha
            or result.get("conclusion") != conclusion or result.get("status") != "completed"):
        raise ValueError("Admission check did not confirm exact head")


def _authorized_check_target(client, event, repository_id):
    """Do not publish even a failure for a foreign or stale PR event."""
    pr = event.get("pull_request")
    number = event.get("number")
    if not isinstance(pr, dict) or type(number) is not int or number <= 0:
        raise ValueError("Unverified check target")
    head, base = pr.get("head"), pr.get("base")
    if not isinstance(head, dict) or not isinstance(base, dict):
        raise ValueError("Unverified check target")
    sha, branch = head.get("sha"), head.get("ref")
    if (not isinstance(sha, str) or not SHA.fullmatch(sha) or not isinstance(branch, str)
            or not re.fullmatch(r"data/weekly-recovery-[0-9]{4}-[0-9]{2}-[0-9]{2}", branch)
            or base.get("ref") != "main" or not isinstance(base.get("sha"), str)
            or not SHA.fullmatch(base["sha"])):
        raise ValueError("Unverified check target")
    for part in (head, base):
        repo = part.get("repo")
        if not isinstance(repo, dict) or type(repo.get("id")) is not int or repo["id"] != repository_id:
            raise ValueError("Unverified check target")
    snapshot = client.inventory()
    if not isinstance(snapshot, dict) or set(snapshot) != {"branches", "pull_requests"}:
        raise ValueError("Unverified check target")
    branches, prs = snapshot["branches"], snapshot["pull_requests"]
    if not isinstance(branches, dict) or not isinstance(prs, list):
        raise ValueError("Unverified check target")
    matches = [item for item in prs if isinstance(item, dict) and item.get("number") == number]
    expected = {"number": number, "branch": branch, "base": "main", "head": sha, "state": "open",
                "head_repository_id": repository_id, "base_repository_id": repository_id}
    if len(matches) != 1 or matches[0] != expected or branches.get(branch) != sha:
        raise ValueError("Unverified check target")
    _main(client, base["sha"])
    return sha


def run_and_publish():
    """Publish failure on a rejected candidate; never expose exception details."""
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
            or os.environ.get("GITHUB_EVENT_NAME") != "pull_request_target"):
        raise ValueError("Unexpected pull request runner context")
    repository_id = _positive_env("GITHUB_REPOSITORY_ID")
    event = _event()
    client = GitHubWeeklyClient(repository=REPOSITORY, repository_id=repository_id,
                                token=os.environ.get("GITHUB_TOKEN", ""))
    sha = _authorized_check_target(client, event, repository_id)
    try:
        result = main()
        if result.get("head_sha") != sha:
            raise ValueError("Pull request event changed")
    except Exception:
        try:
            if _authorized_check_target(client, _event(), repository_id) != sha:
                raise ValueError("Unverified check target")
        except Exception:
            raise ValueError("Weekly recovery admission failed; check target unverified") from None
        publish_result(client, sha, "failure")
        raise ValueError("Weekly recovery admission failed") from None
    if _authorized_check_target(client, _event(), repository_id) != sha:
        raise ValueError("Weekly recovery admission failed; check target changed")
    publish_result(client, sha, "success")
    return result


if __name__ == "__main__":
    run_and_publish()
