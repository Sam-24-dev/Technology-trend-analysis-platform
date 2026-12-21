"""Build a recovery bundle from independently admitted source artifacts.

The caller supplies authenticated GitHub transport and trusted job outputs;
neither source archive is permitted to supply its own evidence.
"""

import hashlib
import io
import os
import re
import stat
import tempfile
import zipfile
from pathlib import Path

from base_etl import _reject_linked_output
from quality.core_recovery_bundle import build_core_recovery_bundle
from quality.source_freshness import (
    REQUIRED_SOURCE_DATASETS,
    check_recovery_core_freshness,
)

from scripts.check_etl_run_admission import admit
from scripts.check_weekly_bundle_content import verify_weekly_bundle_content

MAX_SOURCE_BYTES = 64 * 1024 * 1024


def build_admitted_weekly_bundle(transport, expected, *, source_artifacts, source_evidence,
                                  destination, output_root, clock=None,
                                  historical_root=None, historical_archive=None, expected_admission=None,
                                  before_promotion=None, source_phase="aggregate", generation_time=None):
    """Build recovery under a caller-owned exclusive output root."""
    if source_phase not in ("aggregate", "reconstruct", "recover_sources"):
        raise ValueError("Invalid source admission phase")
    if (historical_root is None) != (historical_archive is None):
        raise ValueError("Historical source and independent evidence must be supplied together")
    root_dir = _reject_linked_output(output_root).resolve(strict=True)
    target = _reject_linked_output(destination)
    if not root_dir.is_dir() or target.parent.resolve(strict=True) != root_dir or target.exists():
        raise ValueError("Bundle destination must be new and directly inside the exclusive output root")
    sources = ("github", "stackoverflow")
    if not isinstance(source_artifacts, dict) or set(source_artifacts) != set(sources):
        raise ValueError("Both mandatory source artifacts are required")
    if not isinstance(source_evidence, dict) or set(source_evidence) != set(sources):
        raise ValueError("Independent source evidence is required")
    ids = {}
    for source in sources:
        item = source_artifacts[source]
        if not isinstance(item, dict) or set(item) != {"id", "archive"}:
            raise ValueError("Invalid source artifact")
        if type(item["id"]) is not int or item["id"] <= 0 or not isinstance(item["archive"], bytes):
            raise ValueError("Invalid source artifact identity")
        if len(item["archive"]) > MAX_SOURCE_BYTES:
            raise ValueError("Source artifact exceeds size limit")
        ids[source] = item["id"]
    before = admit(transport, expected, source_phase, reddit_status="unavailable",
                   native_ids=ids, community_unavailable=True)
    if expected_admission is not None and before != expected_admission:
        raise ValueError("Source admission changed during download")
    admitted = {name: (artifact_id, digest) for name, artifact_id, digest in before.artifacts}
    summaries, hashes, contents = [], {}, {}
    for source in sources:
        evidence = source_evidence[source]
        required = {"datos/latest/" + name + ".csv" for name in REQUIRED_SOURCE_DATASETS[source]}
        if (not isinstance(evidence, dict) or set(evidence) != {"summaries", "sha256"}
                or not isinstance(evidence["sha256"], dict) or set(evidence["sha256"]) != required
                or not isinstance(evidence["summaries"], list)
                or any(not isinstance(s, dict) or not isinstance(s.get("dataset"), str)
                       for s in evidence["summaries"])
                or {s.get("dataset") for s in evidence["summaries"]} != set(REQUIRED_SOURCE_DATASETS[source])
                or len(evidence["summaries"]) != len(required)):
            raise ValueError("Invalid independent source evidence")
        data = source_artifacts[source]["archive"]
        if admitted.get(source) != (ids[source], "sha256:" + hashlib.sha256(data).hexdigest()):
            raise ValueError("Source artifact identity or digest mismatch")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                names = [entry.filename for entry in entries]
                if (len(names) != len(set(names)) or set(names) != required
                        or sum(entry.file_size for entry in entries) > MAX_SOURCE_BYTES):
                    raise ValueError("Unexpected source archive paths")
                for entry in entries:
                    digest = evidence["sha256"][entry.filename]
                    mode = entry.external_attr >> 16
                    if (not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                            or entry.orig_filename != entry.filename or entry.is_dir() or entry.flag_bits & 1
                            or entry.create_system != 3 or not stat.S_ISREG(mode)
                            or stat.S_IMODE(mode) != 0o644 or entry.file_size > MAX_SOURCE_BYTES):
                        raise ValueError("Invalid source archive member")
                    payload = archive.read(entry)
                    if len(payload) != entry.file_size or hashlib.sha256(payload).hexdigest() != digest:
                        raise ValueError("Source data differs from independent evidence")
                    contents[entry.filename] = payload
        except (zipfile.BadZipFile, RuntimeError, EOFError) as exc:
            raise ValueError("Invalid source archive") from exc
        hashes.update(evidence["sha256"])
        summaries.extend(evidence["summaries"])
    with tempfile.TemporaryDirectory(prefix="weekly-source-", dir=root_dir) as temporary:
        root = Path(temporary) / "source"
        root.mkdir()
        for name, payload in contents.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
        candidate = Path(temporary) / "bundle"
        generation_clock = clock if generation_time is None else lambda: generation_time
        build_core_recovery_bundle(root, candidate, summaries=summaries, expected_sha256=hashes,
                                   clock=generation_clock, include_ui=True, historical_root=historical_root,
                                   historical_archive=historical_archive)
        buffer = io.BytesIO()
        inventory = {}
        with zipfile.ZipFile(buffer, "w") as archive:
            for path in sorted(candidate.rglob("*")):
                if not path.is_file():
                    continue
                name = path.relative_to(candidate).as_posix()
                payload = path.read_bytes()
                inventory[name] = {"size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | 0o644) << 16
                archive.writestr(entry, payload)
        if any(inventory.get(name, {}).get("sha256") != digest for name, digest in hashes.items()):
            raise ValueError("Generated bundle differs from trusted sources")
        encoded = buffer.getvalue()
        verify_weekly_bundle_content(encoded, trusted_archive_sha256=hashlib.sha256(encoded).hexdigest(),
                                     trusted_inventory=inventory, trusted_summaries=summaries, clock=clock,
                                     trusted_historical_archive=historical_archive)
        after = admit(transport, expected, source_phase, reddit_status="unavailable",
                      native_ids=ids, community_unavailable=True)
        if after != before:
            raise ValueError("Source identity changed during bundle creation")
        if before_promotion is not None:
            if not callable(before_promotion):
                raise TypeError("Before-promotion guard must be callable")
            if before_promotion() is not True:
                raise ValueError("Before-promotion guard did not pass")
        check_recovery_core_freshness(summaries, clock=clock)
        present = [path for path in candidate.rglob("*") if path.is_file()]
        if {path.relative_to(candidate).as_posix() for path in present} != set(inventory):
            raise ValueError("Generated bundle changed before promotion")
        for path in present:
            _reject_linked_output(path)
            name = path.relative_to(candidate).as_posix()
            data = path.read_bytes()
            if (len(data) != inventory[name]["size"]
                    or hashlib.sha256(data).hexdigest() != inventory[name]["sha256"]):
                raise ValueError("Generated bundle changed before promotion")
        _reject_linked_output(root_dir)
        if target.exists():
            raise ValueError("Bundle destination already exists")
        os.rename(candidate, target)
    return before
