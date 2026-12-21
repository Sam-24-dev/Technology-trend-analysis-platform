"""Run one strict source and expose evidence through the trusted job output."""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

def _load_dependencies():
    """Load source modules after resolving the backend path for direct execution."""
    from base_etl import _reject_linked_output, strict_recovery_requested
    from github_etl import GitHubETL
    from quality.source_freshness import REQUIRED_SOURCE_DATASETS, parse_recovery_utc
    from stackoverflow_etl import StackOverflowETL

    return (_reject_linked_output, strict_recovery_requested, GitHubETL,
            REQUIRED_SOURCE_DATASETS, parse_recovery_utc, StackOverflowETL)


(_reject_linked_output, strict_recovery_requested, GitHubETL,
 REQUIRED_SOURCE_DATASETS, parse_recovery_utc, StackOverflowETL) = _load_dependencies()

EVIDENCE_MARKER = "TTAP_RECOVERY_EVIDENCE_V1="


def validate_source_evidence(source, evidence):
    """Validate the public, bounded evidence emitted by the trusted source job."""
    import re
    if source not in ("github", "stackoverflow") or not isinstance(evidence, dict) or set(evidence) != {"summaries", "sha256"}:
        raise ValueError("Invalid source evidence")
    required = set(REQUIRED_SOURCE_DATASETS[source])
    summaries, hashes = evidence["summaries"], evidence["sha256"]
    if (not isinstance(summaries, list) or len(summaries) != len(required)
            or not isinstance(hashes, dict) or set(hashes) != {"datos/latest/" + name + ".csv" for name in required}):
        raise ValueError("Incomplete source evidence")
    seen = set()
    for summary in summaries:
        if (not isinstance(summary, dict) or set(summary) != {"dataset", "row_count", "quality_status", "updated_at_utc"}
                or not isinstance(summary["dataset"], str) or summary["dataset"] not in required
                or summary["dataset"] in seen or type(summary["row_count"]) is not int
                or summary["row_count"] < 1 or summary["quality_status"] != "pass"):
            raise ValueError("Invalid source summary")
        parse_recovery_utc(summary["updated_at_utc"])
        seen.add(summary["dataset"])
    if any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value) for value in hashes.values()):
        raise ValueError("Invalid source digest")
    return evidence


def _job_output_path():
    """Require an existing runner-owned output file under RUNNER_TEMP."""
    temporary = os.environ.get("RUNNER_TEMP")
    output = os.environ.get("GITHUB_OUTPUT")
    if not temporary or not output:
        raise ValueError("Recovery source requires a runner job output")
    if ".." in Path(temporary).parts or ".." in Path(output).parts:
        raise ValueError("Recovery job output contains parent traversal")
    root = _reject_linked_output(temporary).resolve(strict=True)
    path = _reject_linked_output(output).resolve(strict=True)
    if not root.is_dir() or not path.is_file() or not path.is_relative_to(root) or path == root:
        raise ValueError("Recovery job output is outside the runner temporary directory")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run a strict recovery source and emit trusted evidence")
    parser.add_argument("--source", choices=("github", "stackoverflow"), required=True)
    args = parser.parse_args(argv)
    if not strict_recovery_requested():
        raise ValueError("Recovery source requires TTAP_RECOVERY_STRICT=1")
    output = _job_output_path()
    original = output.stat()
    if not original.st_ino:
        raise ValueError("Recovery job output identity is unavailable")
    extractor = {"github": GitHubETL, "stackoverflow": StackOverflowETL}[args.source](strict_recovery=True)
    extractor.ejecutar()
    evidence = validate_source_evidence(args.source, extractor.recovery_evidence())
    encoded = json.dumps(evidence, separators=(",", ":"), ensure_ascii=True)
    # The runner output is a separate trust channel from uploaded artifact bytes.
    if _job_output_path() != output or not os.path.samestat(original, output.stat()):
        raise ValueError("Recovery job output changed")
    descriptor = os.open(output, os.O_WRONLY | os.O_APPEND)
    with os.fdopen(descriptor, "a", encoding="utf-8", newline="\n") as stream:
        if not os.path.samestat(original, os.fstat(stream.fileno())) or not os.path.samestat(original, output.stat()):
            raise ValueError("Recovery job output changed")
        stream.write("recovery_evidence=" + encoded + "\n")
    if _job_output_path() != output or not os.path.samestat(original, output.stat()):
        raise ValueError("Recovery job output changed")
    print(EVIDENCE_MARKER + encoded)


if __name__ == "__main__":
    main()
