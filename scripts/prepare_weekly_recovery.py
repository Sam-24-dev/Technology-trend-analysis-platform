"""Admit, download and build an exact-attempt weekly recovery bundle.

The caller supplies authenticated client, trusted job evidence and an exclusive
output directory. This function performs no publication or deployment.
"""

from datetime import timedelta

from quality.source_freshness import parse_recovery_utc, recovery_execution_time

from scripts.build_admitted_weekly_bundle import build_admitted_weekly_bundle
from scripts.check_etl_run_admission import JOBS, _collection, _get, _run, admit
from scripts.read_source_job_evidence import read_source_job_evidence


def _producer_window(client, expected, source_evidence, window_start_utc, window_end_utc, clock, phase):
    start, end = parse_recovery_utc(window_start_utc), parse_recovery_utc(window_end_utc)
    if (start.weekday() != 0 or (start.hour, start.minute, start.second, start.microsecond) != (8, 17, 0, 0)
            or end - start != timedelta(days=7)):
        raise ValueError("Invalid UTC weekly window")
    root = f"/repos/{expected.repository}/actions/runs/{expected.run_id}"
    run, _ = _get(client.transport, root)
    attempt, _ = _get(client.transport, root + f"/attempts/{expected.attempt}")
    identity = {"id": expected.run_id, "run_attempt": expected.attempt, "workflow_id": expected.workflow_id,
                "head_sha": expected.sha, "head_branch": expected.branch, "path": expected.path}
    recovering = phase == "recover_sources"
    _, admitted_state = _run(client.transport, expected, phase)
    for payload in (run, attempt):
        wanted_state = ("in_progress", None) if phase == "aggregate" else ("completed", "success")
        if recovering:
            wanted_state = admitted_state
        wanted_identity = {k: v for k, v in identity.items() if k != "run_attempt"} if recovering and payload is run else identity
        if (any(type(payload.get(key)) is not type(value) or payload[key] != value for key, value in wanted_identity.items())
                or (not (recovering and payload is run)
                    and (payload.get("status"), payload.get("conclusion")) != wanted_state)):
            raise ValueError("Producer run or attempt identity drift")
        for key in ("repository", "head_repository"):
            repo = payload.get(key)
            if (not isinstance(repo, dict) or type(repo.get("id")) is not int
                    or repo["id"] != expected.repository_id or repo.get("full_name") != expected.repository):
                raise ValueError("Producer repository drift")
    created = parse_recovery_utc(run.get("created_at"))
    started = parse_recovery_utc(attempt.get("run_started_at"))
    now = recovery_execution_time(clock)
    if not start <= created <= started < end or started > now or (phase == "aggregate" and now >= end):
        raise ValueError("Producer run or attempt is outside the weekly window")
    if not isinstance(source_evidence, dict) or set(source_evidence) != {"github", "stackoverflow"}:
        raise ValueError("Independent source evidence is required")
    jobs = _collection(client.transport, root + f"/attempts/{expected.attempt}/jobs", "jobs")
    intervals = []
    for source, evidence in source_evidence.items():
        matching = [job for job in jobs if job.get("name") == JOBS[source]]
        if len(matching) != 1:
            raise ValueError("Missing or duplicate source job")
        job = matching[0]
        if (type(job.get("run_id")) is not int or job["run_id"] != expected.run_id
                or type(job.get("run_attempt")) is not int or job["run_attempt"] != expected.attempt
                or job.get("head_sha") != expected.sha
                or (job.get("status"), job.get("conclusion")) != ("completed", "success")):
            raise ValueError("Source job identity or status drift")
        job_start, job_end = parse_recovery_utc(job.get("started_at")), parse_recovery_utc(job.get("completed_at"))
        if not started <= job_start <= job_end <= now:
            raise ValueError("Source job is outside the producer attempt")
        intervals.append((source, job["id"], job_start, job_end))
        if not isinstance(evidence, dict) or not isinstance(evidence.get("summaries"), list):
            raise TypeError("Invalid source evidence")
        for summary in evidence["summaries"]:
            if not isinstance(summary, dict):
                raise TypeError("Invalid source summary")
            observed = parse_recovery_utc(summary.get("updated_at_utc"))
            # GitHub reports job completion to whole-second precision.
            if not job_start <= observed < job_end + timedelta(seconds=1) or observed > now:
                raise ValueError("Source observation is outside its producer job")
    return created, started, tuple(sorted(intervals))


def prepare_weekly_recovery(client, expected, *, source_ids, source_evidence, output_root,
                            window_start_utc, window_end_utc, clock=None,
                            historical_root=None, historical_archive=None, source_phase="aggregate",
                            generation_time=None):
    """Reject invalid jobs before downloading bytes from the exact source artifacts."""
    if source_phase not in ("aggregate", "reconstruct", "recover_sources"):
        raise ValueError("Invalid source admission phase")
    if (not isinstance(source_ids, dict) or set(source_ids) != {"github", "stackoverflow"}
            or any(type(value) is not int or value <= 0 for value in source_ids.values())):
        raise ValueError("Both source artifact identities are required")
    first = admit(client.transport, expected, source_phase, reddit_status="unavailable",
                  native_ids=source_ids, community_unavailable=True)
    producer = _producer_window(client, expected, source_evidence, window_start_utc, window_end_utc, clock, source_phase)
    if {name for name, _, _ in first.artifacts} != set(source_ids):
        raise ValueError("Unexpected admitted source artifacts")
    for source, job_id, _, _ in producer[2]:
        recorded = read_source_job_evidence(source, client.download_job_log(job_id))
        if recorded != source_evidence[source]:
            raise ValueError("Source job output differs from authenticated job log")
    archives = {name: {"id": artifact_id, "archive": client.download_artifact(artifact_id)}
                for name, artifact_id in source_ids.items()}
    target = output_root / "bundle"
    def check_before_promotion():
        if _producer_window(client, expected, source_evidence, window_start_utc, window_end_utc, clock, source_phase) != producer:
            raise ValueError("Producer timing changed during validation")
        return True
    final = build_admitted_weekly_bundle(client.transport, expected, source_artifacts=archives,
        source_evidence=source_evidence, destination=target, output_root=output_root, clock=clock,
        historical_root=historical_root, historical_archive=historical_archive, expected_admission=first,
        before_promotion=check_before_promotion, source_phase=source_phase, generation_time=generation_time)
    if final != first:
        raise ValueError("Source admission changed during download")
    return {"bundle": target, "admission": final}
