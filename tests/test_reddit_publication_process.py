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


@pytest.mark.parametrize("failure", ["terminate", "query"])
def test_unverified_tree_termination_is_fatal_to_remote_reconciliation(tmp_path, monkeypatch, failure):
    calls = []

    class JobAPI:
        def TerminateJobObject(self, _job, _code):
            calls.append("terminate")
            if failure == "terminate":
                ctypes.set_last_error(5)
                return False
            return True

        def QueryInformationJobObject(self, *_args):
            calls.append("query")
            ctypes.set_last_error(5)
            return False

    def operation(*_args, **_kwargs):
        process.stop_job(JobAPI(), 1)

    start, _ = publisher.window("2026-12-06")
    monkeypatch.setattr(publisher, "utc_now", lambda: start + timedelta(minutes=5))
    monkeypatch.setattr(publisher, "run_command", operation)
    with pytest.raises(RuntimeError, match="termination is UNKNOWN"):
        publisher.run_remote(tmp_path, "2026-12-06", "git", "push")
    assert calls == (["terminate"] if failure == "terminate" else ["terminate", "query"])


@pytest.mark.parametrize("failure", ["error", "not_signaled"])
def test_unverified_cleanup_wait_is_fatal(tmp_path, monkeypatch, failure):
    import _winapi

    original = _winapi.WaitForSingleObject
    calls = []

    def wait(handle, timeout):
        calls.append(timeout)
        if len(calls) == 2:
            if failure == "error":
                raise OSError("fixture wait failed")
            return _winapi.WAIT_TIMEOUT
        return original(handle, timeout)

    monkeypatch.setattr(_winapi, "WaitForSingleObject", wait)
    start, _ = publisher.window("2026-12-06")
    monkeypatch.setattr(publisher, "utc_now", lambda: start + timedelta(minutes=5))
    with pytest.raises(RuntimeError, match="termination is UNKNOWN"):
        publisher.run_remote(tmp_path, "2026-12-06", sys.executable, "-I", "-B", "-c", "pass")
    assert len(calls) == 2 and calls[-1] == 5000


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


@pytest.mark.parametrize("failure", ["assignment", "cutoff"])
def test_suspended_operation_is_not_started(tmp_path, monkeypatch, failure):
    import _winapi

    api = process.kernel()
    assign = api.AssignProcessToJobObject
    launch = _winapi.CreateProcess
    handles = []
    crossed_cutoff = False
    real_clock = time.monotonic

    def capture_handle(*args):
        info = launch(*args)
        current = _winapi.GetCurrentProcess()
        handles.append(_winapi.DuplicateHandle(current, info[0], current, 0, False, _winapi.DUPLICATE_SAME_ACCESS))
        return info

    def try_assign(job, handle):
        nonlocal crossed_cutoff
        if failure == "assignment":
            ctypes.set_last_error(5)
            return False
        assigned = assign(job, handle)
        crossed_cutoff = True
        return assigned

    def reject_resume(thread):
        pytest.fail("The suspended operation must not be resumed")

    monkeypatch.setattr(_winapi, "CreateProcess", capture_handle)
    monkeypatch.setattr(api, "AssignProcessToJobObject", try_assign)
    monkeypatch.setattr(api, "ResumeThread", reject_resume)
    monkeypatch.setattr(process, "kernel", lambda: api)
    monkeypatch.setattr(process, "time", type("FixtureClock", (), {
        "monotonic": staticmethod(lambda: real_clock() + (100 if crossed_cutoff else 0)), "sleep": time.sleep,
    }))
    marker = tmp_path / "started"
    try:
        expected = OSError if failure == "assignment" else subprocess.TimeoutExpired
        with pytest.raises(expected) as error:
            process.run_command(
                [sys.executable, "-I", "-B", "-c", "from pathlib import Path; Path('started').touch()"],
                cwd=tmp_path, timeout=5, env=dict(os.environ),
            )
        if failure == "assignment":
            assert error.value.winerror == 5
        assert len(handles) == 1
        assert _winapi.WaitForSingleObject(handles[0], 0) == _winapi.WAIT_OBJECT_0
        assert not marker.exists()
    finally:
        for handle in handles:
            _winapi.CloseHandle(handle)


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
