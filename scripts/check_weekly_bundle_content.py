"""Validate recovery bundle content against independent evidence.

This does not authenticate an artifact or authorize publication. Bind it to
an exact producer attempt separately, and supply independently trusted inputs.
"""

import io
import json
import tempfile
import zipfile
from pathlib import Path

from config.run_manifest_public_contract import validate_public_run_manifest
from quality.core_recovery_bundle import CORE_PATHS, build_core_recovery_bundle
from quality.source_freshness import (
    check_recovery_core_freshness,
    parse_recovery_utc,
    recovery_execution_time,
)
from quality.weekly_artifact_integrity import (
    CORE_UI_PATHS,
    HISTORICAL_PATHS,
    verify_core_ui_archive,
)
from scripts.check_etl_run_admission import _unique


def verify_weekly_bundle_content(archive, *, trusted_archive_sha256,
                                 trusted_inventory, trusted_summaries, clock=None,
                                 trusted_historical_archive=None):
    """Rebuild exact contents; production callers must use the default UTC clock."""
    historical = trusted_historical_archive is not None
    verify_core_ui_archive(archive, trusted_archive_sha256=trusted_archive_sha256,
                           trusted_inventory=trusted_inventory, historical=historical)
    if historical and (not isinstance(trusted_historical_archive, dict)
            or set(trusted_historical_archive) != {"git_commit", "sha256"}
            or not isinstance(trusted_historical_archive["sha256"], dict)
            or set(trusted_historical_archive["sha256"]) != HISTORICAL_PATHS
            or any(trusted_historical_archive["sha256"][name] != trusted_inventory[name]["sha256"]
                   for name in HISTORICAL_PATHS)):
        raise ValueError("Independent historical archive identity mismatch")
    allowed = CORE_UI_PATHS | (HISTORICAL_PATHS if historical else frozenset())
    now = recovery_execution_time(clock)
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        data = {name: bundle.read(name) for name in allowed}
    def invalid_constant(_value):
        raise ValueError("Invalid manifest JSON constant")
    try:
        manifest = json.loads(data["frontend/assets/data/run_manifest.json"],
                              object_pairs_hook=_unique, parse_constant=invalid_constant)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid manifest JSON") from exc
    valid, _ = validate_public_run_manifest(manifest)
    if not valid or manifest.get("community_status") != ("historical" if historical else "unavailable"):
        raise ValueError("Unsupported or invalid recovery manifest")
    if not isinstance(trusted_summaries, list):
        raise TypeError("Independent core summaries required")
    def by_dataset(summaries):
        if any(not isinstance(item, dict) or not isinstance(item.get("dataset"), str)
               for item in summaries):
            raise ValueError("Invalid core summaries")
        result = {item["dataset"]: item for item in summaries}
        if len(result) != len(summaries):
            raise ValueError("Duplicate core summaries")
        return result
    if by_dataset(manifest["dataset_summaries"]) != by_dataset(trusted_summaries):
        raise ValueError("Manifest differs from trusted summaries")
    check_recovery_core_freshness(trusted_summaries, clock=lambda: now)
    generated = parse_recovery_utc(manifest["generated_at_utc"])
    if generated > now:
        raise ValueError("Manifest timestamp is in the future")
    # The original timestamp is used solely to reproduce the bytes. Freshness
    # above always uses the real execution clock (or a test-injected clock).
    with tempfile.TemporaryDirectory(prefix="weekly-bundle-verify-") as temporary:
        root = Path(temporary)
        source = root / "input"
        source.mkdir()
        for name in CORE_PATHS:
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data[name])
        historical_root = None
        if historical:
            historical_root = root / "historical"
            historical_root.mkdir()
            for name in HISTORICAL_PATHS:
                path = historical_root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data[name])
        expected = {name: trusted_inventory[name]["sha256"] for name in CORE_PATHS}
        output = root / "reconstructed"
        build_core_recovery_bundle(source, output, summaries=trusted_summaries,
                                   expected_sha256=expected, clock=lambda: generated,
                                   include_ui=True, historical_root=historical_root,
                                   historical_archive=trusted_historical_archive)
        if any((output / name).read_bytes() != data[name] for name in allowed):
            raise ValueError("Bundle differs from independently reconstructed content")
