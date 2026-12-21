"""Read exact job-bound source evidence without contacting GitHub."""

import json

import pytest

from scripts.read_source_job_evidence import read_source_job_evidence
from scripts.run_recovery_source import EVIDENCE_MARKER
from tests.test_run_recovery_source import source_evidence


def line(data):
    return ("2026-12-14T00:00:00.123Z " + EVIDENCE_MARKER + data + "\n").encode()


@pytest.mark.parametrize("source", ["github", "stackoverflow"])
def test_exact_source_record_is_read(source):
    evidence = source_evidence(source)
    assert read_source_job_evidence(source, line(json.dumps(evidence))) == evidence


def test_duplicate_records_are_rejected():
    data = line(json.dumps(source_evidence("github")))
    with pytest.raises(ValueError, match="missing or ambiguous"):
        read_source_job_evidence("github", data + data)


@pytest.mark.parametrize("data", [b"", b"\xff", line('{}'), line('{"x":1,"x":2}')])
def test_missing_or_invalid_records_are_rejected(data):
    with pytest.raises(ValueError):
        read_source_job_evidence("github", data)


def test_other_source_evidence_is_rejected():
    with pytest.raises(ValueError):
        read_source_job_evidence("github", line(json.dumps(source_evidence("stackoverflow"))))
