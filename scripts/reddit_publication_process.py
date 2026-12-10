"""Run a publication command in an owned Windows job, including its descendants."""

import ctypes
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid


def kernel():
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "CreateJobObjectW": (wt.HANDLE, [wt.LPVOID, wt.LPCWSTR]),
        "CreateEventW": (wt.HANDLE, [wt.LPVOID, wt.BOOL, wt.BOOL, wt.LPCWSTR]),
        "OpenEventW": (wt.HANDLE, [wt.DWORD, wt.BOOL, wt.LPCWSTR]),
        "AssignProcessToJobObject": (wt.BOOL, [wt.HANDLE, wt.HANDLE]),
        "SetInformationJobObject": (wt.BOOL, [wt.HANDLE, ctypes.c_int, wt.LPVOID, wt.DWORD]),
        "QueryInformationJobObject": (wt.BOOL, [wt.HANDLE, ctypes.c_int, wt.LPVOID, wt.DWORD, wt.LPVOID]),
        "TerminateJobObject": (wt.BOOL, [wt.HANDLE, wt.UINT]),
        "WaitForSingleObject": (wt.DWORD, [wt.HANDLE, wt.DWORD]),
        "SetEvent": (wt.BOOL, [wt.HANDLE]),
        "CloseHandle": (wt.BOOL, [wt.HANDLE]),
    }
    for name, (restype, args) in signatures.items():
        function = getattr(api, name)
        function.restype, function.argtypes = restype, args
    return api


class Limits(ctypes.Structure):
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64),
                ("flags", wt.DWORD), ("min_working", ctypes.c_size_t),
                ("max_working", ctypes.c_size_t), ("active_limit", wt.DWORD),
                ("affinity", ctypes.c_size_t), ("priority", wt.DWORD),
                ("scheduling", wt.DWORD), ("io", ctypes.c_uint64 * 6),
                ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                ("peak_process_memory", ctypes.c_size_t), ("peak_job_memory", ctypes.c_size_t)]


class Accounting(ctypes.Structure):
    _fields_ = [("times", ctypes.c_int64 * 4), ("faults", wt.DWORD),
                ("total", wt.DWORD), ("active", wt.DWORD), ("terminated", wt.DWORD)]


def checked(result):
    if not result:
        raise ctypes.WinError(ctypes.get_last_error())
    return result


def stop_job(api, job):
    checked(api.TerminateJobObject(job, 124))
    stop = time.monotonic() + 5
    while True:
        state = Accounting()
        checked(api.QueryInformationJobObject(job, 1, ctypes.byref(state), ctypes.sizeof(state), None))
        if state.active == 0:
            return
        if time.monotonic() >= stop:
            raise RuntimeError("Owned publication process termination is UNKNOWN; do not retry")
        time.sleep(0.01)


def run_command(args, *, cwd, timeout, env):
    if os.name != "nt":
        raise RuntimeError("Publication process containment requires Windows")
    deadline = time.monotonic() + timeout
    api = kernel()
    job = checked(api.CreateJobObjectW(None, None))
    event = None
    process = None
    assigned = False
    try:
        limits = Limits(flags=0x2000)  # KILL_ON_JOB_CLOSE; no breakaway permission.
        checked(api.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
        name = "Local\\TTAP-publication-" + uuid.uuid4().hex
        event = checked(api.CreateEventW(None, False, False, name))
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                 name, str(deadline), json.dumps(args)],
                cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=err, env=env,
            )
            # The worker cannot launch the operation until it belongs to this job.
            checked(api.AssignProcessToJobObject(job, wt.HANDLE(int(process._handle))))
            assigned = True
            checked(api.SetEvent(event))
            expired = False
            try:
                process.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                expired = True
            finally:
                stop_job(api, job)
                process.wait(timeout=5)
            if expired or process.returncode == 124:
                raise subprocess.TimeoutExpired(args, timeout)
            out.seek(0)
            err.seek(0)
            return subprocess.CompletedProcess(args, process.returncode, out.read(), err.read())
    finally:
        if process is not None and not assigned:
            # This is the unstarted gate worker, never an unrelated process.
            process.kill()
            process.wait(timeout=5)
        if event is not None:
            api.CloseHandle(event)
        api.CloseHandle(job)


def worker():
    api = kernel()
    event = checked(api.OpenEventW(0x100000, False, sys.argv[1]))
    try:
        wait = max(0, float(sys.argv[2]) - time.monotonic())
        if api.WaitForSingleObject(event, int(wait * 1000)) != 0:
            return 124
    finally:
        api.CloseHandle(event)
    if time.monotonic() >= float(sys.argv[2]):
        return 124
    return subprocess.call(json.loads(sys.argv[3]), stdin=subprocess.DEVNULL)


if __name__ == "__main__":
    sys.exit(worker())
