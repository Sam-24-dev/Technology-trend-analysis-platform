"""Bind a core UI archive to a trusted exact-attempt producer response.

This is only an identity and byte-integrity check. It does not admit the bundle
for publication, validate manifest semantics, or authenticate the transport.
"""

from quality.source_freshness import parse_recovery_utc
from quality.weekly_artifact_integrity import verify_core_ui_archive
from scripts.check_etl_run_admission import _get, admit


def check_weekly_bundle_identity(transport, expected, *, artifact_id, archive,
                                 trusted_inventory, window_start_utc, window_end_utc,
                                 include_attempt_started=False, historical=False, phase="publish"):
    """Use authenticated transport and independently pinned inventory from the caller."""
    if type(artifact_id) is not int or artifact_id <= 0:
        raise ValueError("Invalid expected artifact ID")
    if type(include_attempt_started) is not bool:
        raise TypeError("Invalid attempt-time selection")
    if phase not in ("publish", "deploy", "recover"):
        raise ValueError("Invalid identity verification phase")
    start = parse_recovery_utc(window_start_utc)
    end = parse_recovery_utc(window_end_utc)
    if start >= end:
        raise ValueError("Invalid run window")
    args = {"native_ids": {"aggregate": artifact_id}, "community_unavailable": True,
            "reddit_status": "unavailable"}
    before = admit(transport, expected, phase, **args)
    if len(before.artifacts) != 1 or before.artifacts[0][:2] != ("aggregate", artifact_id):
        raise ValueError("Unexpected admitted artifact")
    run_path = f"/repos/{expected.repository}/actions/runs/{expected.run_id}"
    def checked_run():
        run, _ = _get(transport, run_path)
        identity = {"id": expected.run_id, "run_attempt": expected.attempt,
                    "workflow_id": expected.workflow_id, "head_sha": expected.sha,
                    "head_branch": expected.branch, "path": expected.path}
        if phase == "recover":
            identity.pop("run_attempt")
            if type(run.get("run_attempt")) is not int or run["run_attempt"] < expected.attempt:
                raise ValueError("Original attempt is unavailable")
        if any(type(run.get(key)) is not type(value) or run[key] != value
               for key, value in identity.items()):
            raise ValueError("Run identity mismatch")
        for key in ("repository", "head_repository"):
            repo = run.get(key)
            if not isinstance(repo, dict) or type(repo.get("id")) is not int or repo["id"] != expected.repository_id or repo.get("full_name") != expected.repository:
                raise ValueError("Run repository mismatch")
        if phase != "recover" and (run.get("status"), run.get("conclusion")) != before.state:
            raise ValueError("Run state changed during verification")
        created = parse_recovery_utc(run.get("created_at"))
        if not start <= created < end:
            raise ValueError("Run outside expected window")
        return created
    created = checked_run()
    attempt_path = f"/repos/{expected.repository}/actions/runs/{expected.run_id}/attempts/{expected.attempt}"
    def checked_attempt():
        attempt, _ = _get(transport, attempt_path)
        identity = {"id": expected.run_id, "run_attempt": expected.attempt,
                    "workflow_id": expected.workflow_id, "head_sha": expected.sha,
                    "head_branch": expected.branch, "path": expected.path}
        if any(type(attempt.get(key)) is not type(value) or attempt[key] != value
               for key, value in identity.items()):
            raise ValueError("Attempt identity mismatch")
        if (attempt.get("status"), attempt.get("conclusion")) != before.state:
            raise ValueError("Attempt state mismatch")
        for key in ("repository", "head_repository"):
            repo = attempt.get(key)
            if not isinstance(repo, dict) or type(repo.get("id")) is not int or repo["id"] != expected.repository_id or repo.get("full_name") != expected.repository:
                raise ValueError("Attempt repository mismatch")
        started = parse_recovery_utc(attempt.get("run_started_at"))
        if not start <= started < end or started < created:
            raise ValueError("Attempt outside expected window")
        return started
    started = checked_attempt()
    digest = before.artifacts[0][2]
    verify_core_ui_archive(archive, trusted_archive_sha256=digest.removeprefix("sha256:"),
                           trusted_inventory=trusted_inventory, historical=historical)
    after = admit(transport, expected, phase, **args)
    if after != before:
        raise ValueError("Artifact identity changed during verification")
    if checked_attempt() != started:
        raise ValueError("Attempt start time changed during verification")
    if checked_run() != created:
        raise ValueError("Run creation time changed during verification")
    return (before, started) if include_attempt_started else before
