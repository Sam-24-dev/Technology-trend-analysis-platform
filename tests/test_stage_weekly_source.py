"""Stage independently pinned source bytes without accessing a service."""

import hashlib
import json

import pytest

from scripts import stage_weekly_source as runner
from tests.test_run_recovery_source import source_evidence


@pytest.fixture
def context(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    runner_temp = tmp_path / "runner"
    workspace.mkdir()
    runner_temp.mkdir()
    output = runner_temp / "output"
    output.touch()
    evidence = source_evidence("github")
    for index, name in enumerate(evidence["sha256"]):
        path = workspace / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = ("synthetic," + str(index)).encode()
        path.write_bytes(data)
        evidence["sha256"][name] = hashlib.sha256(data).hexdigest()
    for key, value in {"GITHUB_ACTIONS": "true", "TTAP_RECOVERY_STRICT": "1", "GITHUB_WORKSPACE": str(workspace),
                       "RUNNER_TEMP": str(runner_temp), "GITHUB_OUTPUT": str(output),
                       "TTAP_SOURCE_EVIDENCE": json.dumps(evidence)}.items():
        monkeypatch.setenv(key, value)
    return workspace, runner_temp, output, evidence


def test_stages_exact_source_paths_and_preserves_bytes(context):
    workspace, _, output, evidence = context
    target = runner.main(["--source", "github"])
    assert {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()} == set(evidence["sha256"])
    assert all((target / name).read_bytes() == (workspace / name).read_bytes() for name in evidence["sha256"])
    assert output.read_text().strip() == "source_path=" + str(target)


@pytest.mark.parametrize("defect", ["modified", "missing", "wrong_source", "strict", "output"])
def test_rejects_invalid_source_without_emitting_path(context, monkeypatch, defect):
    workspace, runner_temp, output, evidence = context
    path = workspace / next(iter(evidence["sha256"]))
    if defect == "modified":
        path.write_bytes(b"tampered")
    elif defect == "missing":
        path.unlink()
    elif defect == "wrong_source":
        monkeypatch.setenv("TTAP_SOURCE_EVIDENCE", json.dumps(source_evidence("stackoverflow")))
    elif defect == "strict":
        monkeypatch.setenv("TTAP_RECOVERY_STRICT", "0")
    else:
        monkeypatch.setenv("GITHUB_OUTPUT", str(workspace / "outside"))
    with pytest.raises((ValueError, OSError)):
        runner.main(["--source", "github"])
    assert output.read_text() == ""
    assert not list(runner_temp.glob("ttap-source-*"))
