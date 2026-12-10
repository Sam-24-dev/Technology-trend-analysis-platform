"""Exercise real Windows descendant termination, never GitHub or Reddit."""

import ctypes
from datetime import timedelta
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from scripts import publish_reddit_source_package as publisher
from scripts import reddit_publication_process as process

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows process job required")


def test_real_helper_timeout_stops_descendant(tmp_path, monkeypatch):
    child = tmp_path / "child.py"
    child.write_text(
        "import os, pathlib, time\n"
        "pathlib.Path('child.pid').write_text(str(os.getpid()))\n"
        "time.sleep(8)\n"
        "pathlib.Path('too_late').write_text('unsafe')\n"
        "time.sleep(20)\n", encoding="ascii",
    )
    parent = tmp_path / "parent.py"
    parent.write_text(
        "import subprocess, sys, time\n"
        "subprocess.Popen([sys.executable, '-I', '-B', 'child.py'])\n"
        "time.sleep(20)\n", encoding="ascii",
    )
    _, end = publisher.window("2026-12-06")
    monkeypatch.setattr(publisher, "utc_now", lambda: end - timedelta(seconds=6))
    started = time.monotonic()
    with pytest.raises(publisher.ObservationUnavailable) as failure:
        publisher.run_remote(tmp_path, "2026-12-06", sys.executable, "-I", "-B", str(parent))
    duration = time.monotonic() - started
    assert isinstance(failure.value.__cause__, subprocess.TimeoutExpired)
    assert duration < 8, duration
    pid = int((tmp_path / "child.pid").read_text())
    api = process.kernel()
    api.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    api.OpenProcess.restype = ctypes.c_void_p
    handle = api.OpenProcess(0x100000, False, pid)
    if handle:
        try:
            assert api.WaitForSingleObject(handle, 0) == 0, "Descendant is still active"
        finally:
            api.CloseHandle(handle)
    else:
        assert ctypes.get_last_error() == 87
    time.sleep(0.6)
    assert not (tmp_path / "too_late").exists()
    print(f"deadline=6.000 elapsed={duration:.3f} descendant_terminated=1")


def test_process_captures_outputs_and_exit(tmp_path):
    result = process.run_command(
        [sys.executable, "-I", "-B", "-c",
         "import sys; print('out'); print('err', file=sys.stderr); sys.exit(7)"],
        cwd=tmp_path, timeout=5, env=dict(os.environ),
    )
    assert result.returncode == 7 and result.stdout.strip() == b"out" and result.stderr.strip() == b"err"


@pytest.mark.parametrize("stamp,expected", [
    ("2026-12-07T02:00:00Z", "2026-12-06"),
    ("2026-12-07T06:29:59Z", "2026-12-06"),
    ("2026-12-07T06:30:00Z", None),
])
def test_prepared_sha_only_invocation_derives_window(tmp_path, stamp, expected):
    root = Path(__file__).resolve().parents[1]
    runner = (root / "automation/run_reddit_baseline.ps1").read_text(encoding="utf-8")
    preamble = runner[:runner.index("Set-Location $repo")]
    preamble = preamble.replace(
        'Import-Module (Join-Path $PSScriptRoot "reddit_output_transaction.psm1") -Force',
        'Import-Module "' + str(root / "automation/reddit_output_transaction.psm1") + '" -Force',
    )
    fixture = tmp_path / "direct.ps1"
    shim = tmp_path / "admission.cmd"
    shim.write_text(
        '@echo off\n> "%~dp0arguments.txt" echo %*\necho NO_PENDING_PUBLICATION\n', encoding="ascii",
    )
    fixture.write_text(preamble + '\nfunction Get-Date { [datetime]::Parse("' + stamp + '").ToUniversalTime() }\n'
                       '$py="' + str(shim) + '"\nInvoke-PublicationCheck\n', encoding="utf-8")
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(fixture),
         "-PreparedMainSha", "a" * 40], capture_output=True, text=True, timeout=10,
    )
    if expected:
        assert result.returncode == 0, result.stderr
        assert "--window " + expected in (tmp_path / "arguments.txt").read_text()
        assert "--base " + "a" * 40 in (tmp_path / "arguments.txt").read_text()
    else:
        assert result.returncode != 0 and "Publication window closed" in result.stderr
        assert not (tmp_path / "arguments.txt").exists()
