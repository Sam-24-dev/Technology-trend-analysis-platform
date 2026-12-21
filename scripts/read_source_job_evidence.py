"""Parse one exact source-job log obtained through authenticated GitHub API."""

import json
import re

from scripts.check_etl_run_admission import _unique
from scripts.run_recovery_source import EVIDENCE_MARKER, validate_source_evidence


def read_source_job_evidence(source, log_bytes):
    """Require exactly one bounded evidence record in a GitHub timestamped log."""
    if not isinstance(log_bytes, bytes) or len(log_bytes) > 8 * 1024 * 1024:
        raise ValueError("Invalid source job log")
    try:
        text = log_bytes.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError("Source job log is not UTF-8") from exc
    records = []
    for line in text.splitlines():
        match = re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z " + re.escape(EVIDENCE_MARKER) + r"(.+)", line)
        if match:
            records.append(match.group(1))
    if len(records) != 1 or len(records[0]) > 16384:
        raise ValueError("Source job evidence is missing or ambiguous")
    try:
        evidence = json.loads(records[0], object_pairs_hook=_unique,
                              parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid JSON constant")))
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Invalid source job evidence") from exc
    return validate_source_evidence(source, evidence)
