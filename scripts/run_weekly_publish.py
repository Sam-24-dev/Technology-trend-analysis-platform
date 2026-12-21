"""Admit and publish one recovery bundle from an active Actions run.

The publisher token must come from an independently configured GitHub App.
This entrypoint neither creates credentials nor deploys a website.
"""

import hashlib
import io
import json
import os
import sys
import tempfile
import zipfile
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def _load_dependencies():
    from base_etl import _reject_linked_output
    from quality.source_freshness import parse_recovery_utc
    from quality.weekly_artifact_integrity import CORE_UI_PATHS, HISTORICAL_PATHS
    from scripts.check_etl_run_admission import Expected, _get, _unique, admit
    from scripts.check_frontend_assets import enforce_recovery_asset_policy
    from scripts.check_weekly_recovery_bundle import check_weekly_recovery_bundle
    from scripts.github_weekly_client import REPOSITORY, GitHubWeeklyClient
    from scripts.load_weekly_historical import load_base_historical
    from scripts.prepare_weekly_data_commit import _json, _main, prepare_weekly_data_commit, weekly_commit_message
    from scripts.prepare_weekly_recovery import prepare_weekly_recovery
    from scripts.publish_weekly_data import publish_weekly_data
    from scripts.run_weekly_aggregate import _positive_env, _source_evidence
    from scripts.weekly_publication_policy import BRANCH_PREFIX, weekly_branch

    return (_reject_linked_output, parse_recovery_utc, CORE_UI_PATHS, HISTORICAL_PATHS, Expected, _get, _unique, admit,
            enforce_recovery_asset_policy,
            check_weekly_recovery_bundle, REPOSITORY, GitHubWeeklyClient, load_base_historical, _json, _main, prepare_weekly_data_commit,
            weekly_commit_message,
            prepare_weekly_recovery, publish_weekly_data, _positive_env, _source_evidence, BRANCH_PREFIX, weekly_branch)


(_reject_linked_output, parse_recovery_utc, CORE_UI_PATHS, HISTORICAL_PATHS, Expected, _get, _unique, admit,
 enforce_recovery_asset_policy,
 check_weekly_recovery_bundle, REPOSITORY, GitHubWeeklyClient, load_base_historical, _json, _main, prepare_weekly_data_commit,
 weekly_commit_message,
 prepare_weekly_recovery, publish_weekly_data, _positive_env, _source_evidence, BRANCH_PREFIX,
 weekly_branch) = _load_dependencies()


def _manifest_time(archive):
    """Read only a bounded timestamp; the entire archive is admitted later."""
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            names = [entry.filename for entry in bundle.infolist()]
            name = "frontend/assets/data/run_manifest.json"
            if len(names) != len(set(names)) or names.count(name) != 1:
                raise ValueError("Aggregate manifest is missing or ambiguous")
            info = bundle.getinfo(name)
            if info.is_dir() or info.file_size > 128 * 1024:
                raise ValueError("Aggregate manifest exceeds the size limit")
            payload = json.loads(bundle.read(info), object_pairs_hook=_unique,
                parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid JSON constant")))
    except (zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError, RuntimeError, EOFError) as exc:
        raise ValueError("Invalid aggregate manifest") from exc
    if not isinstance(payload, dict):
        raise ValueError("Invalid aggregate manifest")
    return parse_recovery_utc(payload.get("generated_at_utc"))


def _inventory(bundle, *, historical=False):
    root = _reject_linked_output(bundle).resolve(strict=True)
    actual = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    if type(historical) is not bool or actual != CORE_UI_PATHS | (HISTORICAL_PATHS if historical else frozenset()):
        raise ValueError("Reconstructed bundle has unexpected paths")
    result = {}
    for path in sorted(actual):
        item = _reject_linked_output(root / path)
        data = item.read_bytes()
        result[path] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return result


def main():
    if (os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
            or os.environ.get("GITHUB_REF") != "refs/heads/main"):
        raise ValueError("Unexpected recovery repository or branch")
    repository_id = _positive_env("GITHUB_REPOSITORY_ID")
    run_id, attempt = _positive_env("GITHUB_RUN_ID"), _positive_env("GITHUB_RUN_ATTEMPT")
    reader = GitHubWeeklyClient(repository=REPOSITORY, repository_id=repository_id,
                                token=os.environ.get("GITHUB_TOKEN", ""))
    publisher = GitHubWeeklyClient(repository=REPOSITORY, repository_id=repository_id,
                                   token=os.environ.get("TTAP_PUBLISH_TOKEN", ""))
    expected = Expected(REPOSITORY, repository_id, reader.weekly_workflow_id(), os.environ.get("GITHUB_SHA", ""),
                        run_id, attempt)
    run, _ = _get(reader.transport, f"/repos/{REPOSITORY}/actions/runs/{run_id}")
    created = run.get("created_at")
    monday = weekly_branch(created).removeprefix(BRANCH_PREFIX)
    from scripts.recover_weekly_publication import recover_weekly_publication
    runner_temp = _reject_linked_output(os.environ.get("RUNNER_TEMP", "")).resolve(strict=True)
    recovered = recover_weekly_publication(reader, publisher, repository=REPOSITORY,
        repository_id=repository_id, workflow_id=expected.workflow_id, base_sha=expected.sha,
        branch=BRANCH_PREFIX + monday, output_root=runner_temp, current=(run_id, attempt))
    if recovered is not None:
        return recovered
    aggregate_id = _positive_env("TTAP_AGGREGATE_ARTIFACT_ID")
    source_ids = {"github": _positive_env("TTAP_GITHUB_SOURCE_ARTIFACT_ID"),
                  "stackoverflow": _positive_env("TTAP_STACKOVERFLOW_SOURCE_ARTIFACT_ID")}
    evidence = {name: _source_evidence(name) for name in source_ids}
    start = parse_recovery_utc(monday + "T08:17:00Z")
    end = start + timedelta(days=7)
    admission = admit(reader.transport, expected, "publish", reddit_status="unavailable",
                      native_ids={"aggregate": aggregate_id}, community_unavailable=True)
    archive = reader.download_artifact(aggregate_id)
    if admission.artifacts != (("aggregate", aggregate_id, "sha256:" + hashlib.sha256(archive).hexdigest()),):
        raise ValueError("Aggregate artifact differs from authenticated identity")
    generated = _manifest_time(archive)
    runner_temp = _reject_linked_output(os.environ.get("RUNNER_TEMP", "")).resolve(strict=True)
    temporary = Path(tempfile.mkdtemp(prefix="ttap-publish-", dir=runner_temp))
    historical_root, historical_archive = load_base_historical(reader, expected.sha, output_root=temporary)
    reconstructed = prepare_weekly_recovery(reader, expected, source_ids=source_ids, source_evidence=evidence,
        output_root=temporary, window_start_utc=start.isoformat().replace("+00:00", "Z"),
        window_end_utc=end.isoformat().replace("+00:00", "Z"), generation_time=generated,
        historical_root=historical_root, historical_archive=historical_archive)
    enforce_recovery_asset_policy(root=reconstructed["bundle"], references_root=ROOT / "frontend/lib")
    inventory = _inventory(reconstructed["bundle"], historical=historical_archive is not None)
    summaries = [entry for source in ("github", "stackoverflow") for entry in evidence[source]["summaries"]]

    producer = {"run_id": run_id, "attempt": attempt, "workflow_id": expected.workflow_id,
                "artifact_id": aggregate_id}
    candidate = None
    def verify():
        check_weekly_recovery_bundle(reader.transport, expected, artifact_id=aggregate_id, archive=archive,
            trusted_inventory=inventory, trusted_summaries=summaries,
            window_start_utc=start.isoformat().replace("+00:00", "Z"),
            window_end_utc=end.isoformat().replace("+00:00", "Z"), trusted_historical_archive=historical_archive)
        _main(publisher, expected.sha)
        if candidate is not None:
            remote = _json(publisher, "GET", "/git/commits/" + candidate["sha"])
            tree, parents = remote.get("tree"), remote.get("parents")
            if (remote.get("sha") != candidate["sha"] or not isinstance(tree, dict)
                    or tree.get("sha") != candidate["tree"] or not isinstance(parents, list)
                    or len(parents) != 1 or not isinstance(parents[0], dict)
                    or parents[0].get("sha") != expected.sha
                    or remote.get("message") != weekly_commit_message(producer)):
                raise ValueError("Candidate commit identity changed")
        return True

    candidate = prepare_weekly_data_commit(publisher, base_sha=expected.sha, archive=archive,
        archive_sha256=admission.artifacts[0][2].removeprefix("sha256:"), inventory=inventory, verify=verify,
        producer=producer, historical=historical_archive is not None)
    return publish_weekly_data(publisher, run_started_utc=created, candidate_sha=candidate["sha"],
                               repository_id=repository_id, verify=verify)


if __name__ == "__main__":
    main()
