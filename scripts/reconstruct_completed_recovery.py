"""Reconstruct and admit recovery data from a completed producer attempt."""

import hashlib
from datetime import timedelta
from pathlib import Path

from quality.source_freshness import parse_recovery_utc
from scripts.check_etl_run_admission import JOBS, _collection, _get, admit
from scripts.check_weekly_recovery_bundle import check_weekly_recovery_bundle
from scripts.check_frontend_assets import enforce_recovery_asset_policy
from scripts.load_weekly_historical import load_base_historical
from scripts.prepare_weekly_recovery import prepare_weekly_recovery
from scripts.read_source_job_evidence import read_source_job_evidence
from scripts.run_weekly_publish import _inventory, _manifest_time
from scripts.weekly_publication_policy import BRANCH_PREFIX, weekly_branch


def reconstruct_completed_recovery(client, expected, *, artifact_id, output_root, clock=None, recovery=False):
    """Use authenticated GitHub metadata and job logs, not bundle self-attestation."""
    if type(recovery) is not bool or type(artifact_id) is not int or artifact_id <= 0:
        raise ValueError("Invalid aggregate artifact identity")
    phase, source_phase = ("recover", "recover_sources") if recovery else ("deploy", "reconstruct")
    initial = admit(client.transport, expected, phase, reddit_status="unavailable",
                    native_ids={"aggregate": artifact_id}, community_unavailable=True)
    root = f"/repos/{expected.repository}/actions/runs/{expected.run_id}"
    run, _ = _get(client.transport, root)
    created = run.get("created_at")
    monday = weekly_branch(created).removeprefix(BRANCH_PREFIX)
    start = parse_recovery_utc(monday + "T08:17:00Z")
    end = start + timedelta(days=7)
    artifacts = _collection(client.transport, root + "/artifacts", "artifacts")
    jobs = _collection(client.transport, root + f"/attempts/{expected.attempt}/jobs", "jobs")
    source_ids, evidence = {}, {}
    for source in ("github", "stackoverflow"):
        name = f"{source}-data-{expected.run_id}-{expected.attempt}"
        matches = [item for item in artifacts if item.get("name") == name]
        source_jobs = [item for item in jobs if item.get("name") == JOBS[source]]
        if len(matches) != 1 or len(source_jobs) != 1:
            raise ValueError("Source artifact or job is missing or ambiguous")
        source_ids[source] = matches[0]["id"]
        evidence[source] = read_source_job_evidence(source, client.download_job_log(source_jobs[0]["id"]))
    # Validate exact IDs and completed-success state before downloading source bytes.
    admit(client.transport, expected, source_phase, reddit_status="unavailable",
          native_ids=source_ids, community_unavailable=True)
    archive = client.download_artifact(artifact_id)
    digest = "sha256:" + hashlib.sha256(archive).hexdigest()
    if initial.artifacts != (("aggregate", artifact_id, digest),):
        raise ValueError("Aggregate artifact differs from authenticated identity")
    generated = _manifest_time(archive)
    start_utc, end_utc = start.isoformat().replace("+00:00", "Z"), end.isoformat().replace("+00:00", "Z")
    historical_root, historical_archive = load_base_historical(client, expected.sha, output_root=output_root, clock=clock)
    rebuilt = prepare_weekly_recovery(client, expected, source_ids=source_ids, source_evidence=evidence,
        output_root=output_root, window_start_utc=start_utc, window_end_utc=end_utc,
        clock=clock, generation_time=generated, source_phase=source_phase, historical_root=historical_root,
        historical_archive=historical_archive)
    inventory = _inventory(rebuilt["bundle"], historical=historical_archive is not None)
    enforce_recovery_asset_policy(root=rebuilt["bundle"], references_root=Path(__file__).resolve().parents[1] / "frontend/lib")
    summaries = [item for source in ("github", "stackoverflow") for item in evidence[source]["summaries"]]
    check_weekly_recovery_bundle(client.transport, expected, artifact_id=artifact_id, archive=archive,
        trusted_inventory=inventory, trusted_summaries=summaries,
        window_start_utc=start_utc, window_end_utc=end_utc, clock=clock, phase=phase,
        trusted_historical_archive=historical_archive)
    return {"archive": archive, "archive_sha256": digest.removeprefix("sha256:"), "inventory": inventory,
            "summaries": summaries, "created_utc": created, "window_start_utc": start_utc,
            "window_end_utc": end_utc, "historical_archive": historical_archive}
