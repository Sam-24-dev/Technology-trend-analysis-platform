"""Validate an unextracted weekly archive against independently trusted bytes.

This is an integrity primitive, NOT admission: callers must first authenticate
the artifact digest and inventory against the exact GitHub run and attempt.
"""

import hashlib
import io
import re
import stat
import zipfile

from quality.core_recovery_bundle import CORE_PATHS, PUBLIC_DATASETS, UI_JSON
from quality.source_freshness import FINAL_REDDIT_BRIDGES
from reddit_source_package import SCHEMAS

CORE_UI_PATHS = frozenset(CORE_PATHS) | {
    "frontend/assets/data/run_manifest.json",
    *("frontend/assets/data/" + name for name in UI_JSON),
    *("frontend/assets/data/" + name + ".csv" for name in PUBLIC_DATASETS),
}
HISTORICAL_PATHS = frozenset({"datos/" + name for name in SCHEMAS} | {
    "datos/source_packages/reddit/receipt.json",
    *("frontend/assets/data/" + name for name, _ in FINAL_REDDIT_BRIDGES.values()),
})


def verify_core_ui_archive(archive, *, trusted_archive_sha256, trusted_inventory, historical=False):
    """Check the archive and each file against an external pinned inventory.

    The caller establishes provenance independently. This does not authenticate
    GitHub, validate manifest semantics, or admit an artifact for publication.
    """
    if not isinstance(archive, bytes):
        raise TypeError("Archive must be bytes")
    if type(historical) is not bool:
        raise TypeError("Invalid historical selection")
    allowed = CORE_UI_PATHS | (HISTORICAL_PATHS if historical else frozenset())
    if (not isinstance(trusted_archive_sha256, str)
            or not re.fullmatch(r"[0-9a-f]{64}", trusted_archive_sha256)
            or hashlib.sha256(archive).hexdigest() != trusted_archive_sha256):
        raise ValueError("Archive digest mismatch")
    if not isinstance(trusted_inventory, dict) or set(trusted_inventory) != allowed:
        raise ValueError("Trusted inventory must match the exact core UI allowlist")
    for entry in trusted_inventory.values():
        if (not isinstance(entry, dict) or set(entry) != {"size", "sha256"}
                or type(entry["size"]) is not int or entry["size"] < 0
                or not isinstance(entry["sha256"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])):
            raise ValueError("Invalid trusted inventory")
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            entries = bundle.infolist()
            if any(item.orig_filename != item.filename for item in entries):
                raise ValueError("Invalid archive filename")
            names = [item.filename for item in entries]
            if len(names) != len(set(names)) or set(names) != allowed:
                raise ValueError("Unexpected, duplicate or missing archive paths")
            for item in entries:
                expected = trusted_inventory[item.filename]
                mode = item.external_attr >> 16
                if (item.is_dir() or item.flag_bits & 1
                        or item.create_system != 3 or not stat.S_ISREG(mode)
                        or stat.S_IMODE(mode) != 0o644
                        or item.file_size != expected["size"]):
                    raise ValueError("Invalid archive file type, mode or size")
                digest = hashlib.sha256()
                size = 0
                with bundle.open(item) as source:
                    while chunk := source.read(65536):
                        size += len(chunk)
                        if size > expected["size"]:
                            raise ValueError("Archive member exceeds trusted size")
                        digest.update(chunk)
                if size != expected["size"] or digest.hexdigest() != expected["sha256"]:
                    raise ValueError("Archive member identity mismatch")
    except (zipfile.BadZipFile, RuntimeError, EOFError) as exc:
        raise ValueError("Invalid archive") from exc
