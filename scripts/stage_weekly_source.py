"""Stage only the pinned canonical source files for Actions artifact upload."""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))


def _load_dependencies():
    from base_etl import _reject_linked_output
    from scripts.check_etl_run_admission import _unique
    from scripts.run_recovery_source import _job_output_path, validate_source_evidence
    return _reject_linked_output, _unique, _job_output_path, validate_source_evidence


_reject_linked_output, _unique, _job_output_path, validate_source_evidence = _load_dependencies()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Stage canonical source CSVs for a weekly recovery artifact")
    parser.add_argument("--source", choices=("github", "stackoverflow"), required=True)
    args = parser.parse_args(argv)
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("TTAP_RECOVERY_STRICT") != "1":
        raise ValueError("Strict GitHub Actions context is required")
    raw = os.environ.get("TTAP_SOURCE_EVIDENCE", "")
    if not raw or len(raw) > 16384:
        raise ValueError("Missing or oversized source evidence")
    evidence = validate_source_evidence(args.source, json.loads(raw, object_pairs_hook=_unique))
    workspace = _reject_linked_output(os.environ.get("GITHUB_WORKSPACE", "")).resolve(strict=True)
    temporary = _reject_linked_output(os.environ.get("RUNNER_TEMP", "")).resolve(strict=True)
    if not workspace.is_dir() or not temporary.is_dir() or workspace == temporary:
        raise ValueError("Invalid runner directories")
    output = _job_output_path()
    original = output.stat()
    if not original.st_ino:
        raise ValueError("Recovery job output identity is unavailable")
    target = Path(tempfile.mkdtemp(prefix="ttap-source-", dir=temporary))
    try:
        for name, digest in sorted(evidence["sha256"].items()):
            source = _reject_linked_output(workspace / name).resolve(strict=True)
            if not source.is_relative_to(workspace) or not source.is_file() or source.stat().st_size > 64 * 1024 * 1024:
                raise ValueError("Invalid canonical source file")
            data = source.read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Canonical source differs from trusted job evidence")
            destination = target / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        if _job_output_path() != output or not os.path.samestat(original, output.stat()):
            raise ValueError("Recovery job output changed")
        descriptor = os.open(output, os.O_WRONLY | os.O_APPEND)
        with os.fdopen(descriptor, "a", encoding="utf-8", newline="\n") as stream:
            if not os.path.samestat(original, os.fstat(stream.fileno())) or not os.path.samestat(original, output.stat()):
                raise ValueError("Recovery job output changed")
            stream.write("source_path=" + str(target) + "\n")
    except Exception:
        shutil.rmtree(target)
        raise
    return target


if __name__ == "__main__":
    main()
