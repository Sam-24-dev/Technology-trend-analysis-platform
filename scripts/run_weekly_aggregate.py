"""Prepare the admitted weekly bundle inside a GitHub Actions aggregate job."""

import json
import os
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

def _load_dependencies():
    """Load project modules after resolving the checkout paths for direct execution."""
    from base_etl import _reject_linked_output
    from quality.source_freshness import parse_recovery_utc
    from scripts.check_etl_run_admission import Expected, _get, _unique
    from scripts.check_frontend_assets import enforce_recovery_asset_policy
    from scripts.github_weekly_client import REPOSITORY, GitHubWeeklyClient
    from scripts.load_weekly_historical import load_base_historical
    from scripts.prepare_weekly_recovery import prepare_weekly_recovery
    from scripts.run_recovery_source import _job_output_path, validate_source_evidence
    from scripts.weekly_publication_policy import BRANCH_PREFIX, weekly_branch

    return (_reject_linked_output, parse_recovery_utc, Expected, _get, _unique, enforce_recovery_asset_policy, REPOSITORY,
            GitHubWeeklyClient, load_base_historical, prepare_weekly_recovery, _job_output_path, validate_source_evidence,
            BRANCH_PREFIX, weekly_branch)


(_reject_linked_output, parse_recovery_utc, Expected, _get, _unique, enforce_recovery_asset_policy, REPOSITORY,
 GitHubWeeklyClient, load_base_historical, prepare_weekly_recovery, _job_output_path, validate_source_evidence,
 BRANCH_PREFIX, weekly_branch) = _load_dependencies()


def _positive_env(name):
    value = os.environ.get(name, "")
    if not value.isascii() or not value.isdecimal() or value.startswith("0"):
        raise ValueError("Invalid runner identity: " + name)
    return int(value)


def _source_evidence(source):
    raw = os.environ.get("TTAP_" + source.upper() + "_RECOVERY_EVIDENCE", "")
    if not raw or len(raw) > 16384:
        raise ValueError("Missing or oversized source evidence")
    try:
        data = json.loads(raw, object_pairs_hook=_unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid JSON constant")))
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Invalid source evidence JSON") from exc
    return validate_source_evidence(source, data)


def main():
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
            or os.environ.get("GITHUB_REF") != "refs/heads/main"):
        raise ValueError("Unexpected recovery repository or branch")
    repository_id = _positive_env("GITHUB_REPOSITORY_ID")
    run_id = _positive_env("GITHUB_RUN_ID")
    attempt = _positive_env("GITHUB_RUN_ATTEMPT")
    source_ids = {"github": _positive_env("TTAP_GITHUB_SOURCE_ARTIFACT_ID"),
                  "stackoverflow": _positive_env("TTAP_STACKOVERFLOW_SOURCE_ARTIFACT_ID")}
    evidence = {name: _source_evidence(name) for name in source_ids}
    token = os.environ.get("GITHUB_TOKEN", "")
    client = GitHubWeeklyClient(repository=REPOSITORY, repository_id=repository_id, token=token)
    expected = Expected(REPOSITORY, repository_id, client.weekly_workflow_id(), os.environ.get("GITHUB_SHA", ""),
                        run_id, attempt)
    run, _ = _get(client.transport, f"/repos/{REPOSITORY}/actions/runs/{run_id}")
    monday = weekly_branch(run.get("created_at")).removeprefix(BRANCH_PREFIX)
    start = parse_recovery_utc(monday + "T08:17:00Z")
    end = start + timedelta(days=7)
    output = _job_output_path()
    original = output.stat()
    if not original.st_ino:
        raise ValueError("Recovery job output identity is unavailable")
    runner_temp = _reject_linked_output(os.environ.get("RUNNER_TEMP", "")).resolve(strict=True)
    temporary = Path(tempfile.mkdtemp(prefix="ttap-weekly-", dir=runner_temp))
    historical_root, historical_archive = load_base_historical(client, expected.sha, output_root=temporary)
    result = prepare_weekly_recovery(client, expected, source_ids=source_ids, source_evidence=evidence,
        output_root=temporary, window_start_utc=start.isoformat().replace("+00:00", "Z"),
        window_end_utc=end.isoformat().replace("+00:00", "Z"), historical_root=historical_root,
        historical_archive=historical_archive)
    enforce_recovery_asset_policy(root=result["bundle"], references_root=ROOT / "frontend/lib")
    bundle = str(result["bundle"])
    if "\n" in bundle or "\r" in bundle or _job_output_path() != output or not os.path.samestat(original, output.stat()):
        raise ValueError("Recovery job output changed")
    descriptor = os.open(output, os.O_WRONLY | os.O_APPEND)
    with os.fdopen(descriptor, "a", encoding="utf-8", newline="\n") as stream:
        if not os.path.samestat(original, os.fstat(stream.fileno())) or not os.path.samestat(original, output.stat()):
            raise ValueError("Recovery job output changed")
        stream.write("bundle_path=" + bundle + "\n")
    if _job_output_path() != output or not os.path.samestat(original, output.stat()):
        raise ValueError("Recovery job output changed")


if __name__ == "__main__":
    main()
