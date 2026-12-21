"""Strict source runner uses only the separate runner output channel."""

import json
import os
from unittest.mock import MagicMock

import pytest
from quality.source_freshness import REQUIRED_SOURCE_DATASETS

from scripts import run_recovery_source as runner


@pytest.fixture
def setup_runner(tmp_path, monkeypatch):
    output = tmp_path / "output"
    output.touch()
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("TTAP_RECOVERY_STRICT", "1")
    monkeypatch.delenv("ETL_REFERENCE_DATE_UTC", raising=False)
    monkeypatch.delenv("ETL_REFERENCE_DATE", raising=False)
    factory = MagicMock()
    factory.return_value.recovery_evidence.return_value = source_evidence("github")
    monkeypatch.setattr(runner, "GitHubETL", factory)
    monkeypatch.setattr(runner, "StackOverflowETL", factory)
    return output, factory


def source_evidence(source):
    names = REQUIRED_SOURCE_DATASETS[source]
    return {"summaries": [{"dataset": name, "row_count": 1, "quality_status": "pass",
                           "updated_at_utc": "2026-12-14T00:00:00Z"} for name in names],
            "sha256": {"datos/latest/" + name + ".csv": "a" * 64 for name in names}}


@pytest.mark.parametrize("source", ["github", "stackoverflow"])
def test_success_writes_only_separate_job_output(setup_runner, source, capsys):
    output, factory = setup_runner
    factory.return_value.recovery_evidence.return_value = source_evidence(source)
    runner.main(["--source", source])
    factory.assert_called_once_with(strict_recovery=True)
    factory.return_value.ejecutar.assert_called_once_with()
    assert json.loads(output.read_text().removeprefix("recovery_evidence=")) == source_evidence(source)
    assert json.loads(capsys.readouterr().out.strip().removeprefix(runner.EVIDENCE_MARKER)) == source_evidence(source)


def test_failed_source_does_not_emit_evidence(setup_runner):
    output, factory = setup_runner
    factory.return_value.ejecutar.side_effect = SystemExit(1)
    with pytest.raises(SystemExit):
        runner.main(["--source", "github"])
    assert output.read_text() == ""
    factory.return_value.recovery_evidence.assert_not_called()


def test_non_strict_source_does_not_run(setup_runner, monkeypatch):
    output, factory = setup_runner
    monkeypatch.setenv("TTAP_RECOVERY_STRICT", "0")
    with pytest.raises(ValueError, match="requires TTAP_RECOVERY_STRICT"):
        runner.main(["--source", "github"])
    factory.assert_not_called()
    assert output.read_text() == ""


def test_output_outside_runner_temp_does_not_run(setup_runner, tmp_path, monkeypatch):
    output, factory = setup_runner
    nested = tmp_path / "nested"
    nested.mkdir()
    monkeypatch.setenv("RUNNER_TEMP", str(nested))
    with pytest.raises(ValueError, match="outside"):
        runner.main(["--source", "github"])
    factory.assert_not_called()
    assert output.read_text() == ""


def test_changed_job_output_is_rejected_before_writing(setup_runner, tmp_path, monkeypatch):
    output, factory = setup_runner
    other = tmp_path / "other"
    other.touch()
    factory.return_value.ejecutar.side_effect = lambda: monkeypatch.setenv("GITHUB_OUTPUT", str(other))
    with pytest.raises(ValueError, match="output changed"):
        runner.main(["--source", "github"])
    assert output.read_text() == other.read_text() == ""


def test_parent_traversal_does_not_write_outside_runner_temp(setup_runner, tmp_path, monkeypatch):
    output, factory = setup_runner
    nested = tmp_path / "nested"
    nested.mkdir()
    monkeypatch.setenv("RUNNER_TEMP", str(nested))
    monkeypatch.setenv("GITHUB_OUTPUT", str(nested / ".." / output.name))
    with pytest.raises(ValueError, match="parent traversal"):
        runner.main(["--source", "github"])
    factory.assert_not_called()
    assert output.read_text() == ""


def test_replaced_job_output_is_rejected_before_writing(setup_runner, tmp_path):
    output, factory = setup_runner
    replacement = tmp_path / "replacement"
    replacement.write_text("unchanged")
    factory.return_value.ejecutar.side_effect = lambda: os.replace(replacement, output)
    with pytest.raises(ValueError, match="output changed"):
        runner.main(["--source", "github"])
    assert output.read_text() == "unchanged"
