"""Admit a squash-merged recovery PR using its completed producer run."""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def _load_dependencies():
    from base_etl import _reject_linked_output
    from scripts.check_etl_run_admission import Expected
    from scripts.check_weekly_merged_head import check_weekly_merged_head
    from scripts.check_weekly_recovery_bundle import check_weekly_recovery_bundle
    from scripts.github_weekly_client import REPOSITORY, GitHubWeeklyClient
    from scripts.prepare_weekly_data_commit import SHA, _json, parse_weekly_commit_message
    from scripts.reconstruct_completed_recovery import reconstruct_completed_recovery
    from scripts.run_recovery_source import _job_output_path
    from scripts.run_weekly_aggregate import _positive_env
    from scripts.run_weekly_pr_admission import _event
    return (_reject_linked_output, Expected, check_weekly_merged_head, check_weekly_recovery_bundle,
            REPOSITORY, GitHubWeeklyClient, SHA, _json, parse_weekly_commit_message,
            reconstruct_completed_recovery, _job_output_path, _positive_env, _event)


(_reject_linked_output, Expected, check_weekly_merged_head, check_weekly_recovery_bundle,
 REPOSITORY, GitHubWeeklyClient, SHA, _json, parse_weekly_commit_message,
 reconstruct_completed_recovery, _job_output_path, _positive_env, _event) = _load_dependencies()


def main():
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
            or os.environ.get("GITHUB_EVENT_NAME") != "pull_request_target"):
        raise ValueError("Unexpected merged pull request runner context")
    repository_id = _positive_env("GITHUB_REPOSITORY_ID")
    event = _event()
    pr = event.get("pull_request")
    if (event.get("action") != "closed" or type(event.get("number")) is not int or event["number"] <= 0
            or not isinstance(pr, dict) or pr.get("merged") is not True):
        raise ValueError("A merged pull request event is required")
    head, base = pr.get("head"), pr.get("base")
    merge_sha = pr.get("merge_commit_sha")
    if (not isinstance(head, dict) or not isinstance(base, dict) or base.get("ref") != "main"
            or not isinstance(head.get("sha"), str) or not SHA.fullmatch(head["sha"])
            or not isinstance(merge_sha, str) or not SHA.fullmatch(merge_sha)):
        raise ValueError("Invalid merged pull request refs")
    for side in (head, base):
        repo = side.get("repo")
        if not isinstance(repo, dict) or type(repo.get("id")) is not int or repo["id"] != repository_id:
            raise ValueError("Merged pull request event repository differs")
    client = GitHubWeeklyClient(repository=REPOSITORY, repository_id=repository_id,
                                token=os.environ.get("GITHUB_TOKEN", ""))
    client._check_repository()
    repository = _json(client, "GET", "")
    owner = repository.get("owner")
    if not isinstance(owner, dict) or type(owner.get("id")) is not int or owner["id"] <= 0:
        raise ValueError("Repository owner identity is unavailable")
    head_commit = _json(client, "GET", "/git/commits/" + head["sha"])
    parents = head_commit.get("parents")
    if (head_commit.get("sha") != head["sha"] or not isinstance(parents, list) or len(parents) != 1
            or not isinstance(parents[0], dict) or not isinstance(parents[0].get("sha"), str)
            or not SHA.fullmatch(parents[0]["sha"])):
        raise ValueError("Invalid weekly head parent")
    producer = parse_weekly_commit_message(head_commit.get("message"))
    workflow_id = client.weekly_workflow_id()
    if workflow_id != producer["workflow_id"]:
        raise ValueError("Producer workflow identity differs")
    expected = Expected(REPOSITORY, repository_id, workflow_id, parents[0]["sha"],
                        producer["run_id"], producer["attempt"])
    runner_temp = _reject_linked_output(os.environ.get("RUNNER_TEMP", "")).resolve(strict=True)
    temporary = Path(tempfile.mkdtemp(prefix="ttap-merged-admission-", dir=runner_temp))
    admitted = reconstruct_completed_recovery(client, expected, artifact_id=producer["artifact_id"],
                                              output_root=temporary, recovery=True)

    def verify():
        check_weekly_recovery_bundle(client.transport, expected, artifact_id=producer["artifact_id"],
            archive=admitted["archive"], trusted_inventory=admitted["inventory"],
            trusted_summaries=admitted["summaries"], window_start_utc=admitted["window_start_utc"],
            window_end_utc=admitted["window_end_utc"], phase="recover",
            trusted_historical_archive=admitted["historical_archive"])
        return True

    result = check_weekly_merged_head(client, repository_id=repository_id, owner_id=owner["id"],
        pr_number=event["number"], head_sha=head["sha"], merge_sha=merge_sha, base_sha=expected.sha,
        run_created_utc=admitted["created_utc"], producer=producer, archive=admitted["archive"],
        archive_sha256=admitted["archive_sha256"], inventory=admitted["inventory"], verify=verify,
        historical=admitted["historical_archive"] is not None)
    output = _job_output_path()
    original = output.stat()
    if not original.st_ino:
        raise ValueError("Merged admission output identity is unavailable")
    descriptor = os.open(output, os.O_WRONLY | os.O_APPEND)
    with os.fdopen(descriptor, "a", encoding="utf-8", newline="\n") as stream:
        if (not os.path.samestat(original, os.fstat(stream.fileno())) or _job_output_path() != output
                or not os.path.samestat(original, output.stat())):
            raise ValueError("Merged admission output changed")
        stream.write("merge_sha=" + result["merge_sha"] + "\n")
        stream.write("inventory=" + json.dumps(admitted["inventory"], separators=(",", ":")) + "\n")
    return result


if __name__ == "__main__":
    main()
