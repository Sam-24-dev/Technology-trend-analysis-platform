"""Compose exact-attempt identity and core-only recovery content checks.

Authenticated transport and independent input evidence are caller obligations.
This check is not an atomic publication lock and does not publish anything.
"""

import io
import json
import zipfile

from quality.source_freshness import check_recovery_core_freshness, parse_recovery_utc
from scripts.check_etl_run_admission import _unique
from scripts.check_weekly_bundle_content import verify_weekly_bundle_content
from scripts.check_weekly_bundle_identity import check_weekly_bundle_identity


def check_weekly_recovery_bundle(transport, expected, *, artifact_id, archive,
                                 trusted_inventory, trusted_summaries,
                                 window_start_utc, window_end_utc, clock=None,
                                 trusted_historical_archive=None, phase="publish"):
    """Check unavailable or independently pinned historical recovery content."""
    identity_args = {"artifact_id": artifact_id, "archive": archive,
                     "trusted_inventory": trusted_inventory, "window_start_utc": window_start_utc,
                     "window_end_utc": window_end_utc, "include_attempt_started": True,
                     "historical": trusted_historical_archive is not None, "phase": phase}
    before, started = check_weekly_bundle_identity(transport, expected, **identity_args)
    verify_weekly_bundle_content(archive,
        trusted_archive_sha256=before.artifacts[0][2].removeprefix("sha256:"),
        trusted_inventory=trusted_inventory, trusted_summaries=trusted_summaries, clock=clock,
        trusted_historical_archive=trusted_historical_archive)
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        manifest = json.loads(bundle.read("frontend/assets/data/run_manifest.json"),
                              object_pairs_hook=_unique)
    generated = parse_recovery_utc(manifest["generated_at_utc"])
    if not started <= generated < parse_recovery_utc(window_end_utc):
        raise ValueError("Manifest generation is outside the producer attempt window")
    after, final_started = check_weekly_bundle_identity(transport, expected, **identity_args)
    if after != before or final_started != started:
        raise ValueError("Producer identity changed during content validation")
    check_recovery_core_freshness(trusted_summaries, clock=clock)
    return after
