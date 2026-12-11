"""Run a publication command in an owned Windows job, including its descendants."""

import ctypes
from ctypes import wintypes as wt
from contextlib import ExitStack
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time


CREATE_SUSPENDED = 0x00000004


def kernel():
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "CreateJobObjectW": (wt.HANDLE, [wt.LPVOID, wt.LPCWSTR]),
        "AssignProcessToJobObject": (wt.BOOL, [wt.HANDLE, wt.HANDLE]),
        "SetInformationJobObject": (wt.BOOL, [wt.HANDLE, ctypes.c_int, wt.LPVOID, wt.DWORD]),
        "QueryInformationJobObject": (wt.BOOL, [wt.HANDLE, ctypes.c_int, wt.LPVOID, wt.DWORD, wt.LPVOID]),
        "TerminateJobObject": (wt.BOOL, [wt.HANDLE, wt.UINT]),
        "WaitForSingleObject": (wt.DWORD, [wt.HANDLE, wt.DWORD]),
        "ResumeThread": (wt.DWORD, [wt.HANDLE]),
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
    try:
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
    except OSError as exc:
        raise RuntimeError("Owned publication process termination is UNKNOWN; do not retry") from exc


def create_suspended(args, cwd, env, streams):
    import _winapi
    import msvcrt

    executable = shutil.which(args[0], path=env.get("PATH", os.defpath))
    if not executable or Path(executable).suffix.lower() != ".exe":
        raise FileNotFoundError("Publication requires a native executable")
    executable = str(Path(executable).resolve())
    # CPython accepts the standard handles plus an explicit inheritance list.
    current = _winapi.GetCurrentProcess()
    with ExitStack() as handles:
        inherited = []
        for stream in streams:
            handle = _winapi.DuplicateHandle(current, msvcrt.get_osfhandle(stream.fileno()),
                                              current, 0, True, _winapi.DUPLICATE_SAME_ACCESS)
            handles.callback(_winapi.CloseHandle, handle)
            inherited.append(handle)
        startup = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESTDHANDLES,
                                         hStdInput=inherited[0], hStdOutput=inherited[1], hStdError=inherited[2],
                                         lpAttributeList={"handle_list": inherited})
        return _winapi.CreateProcess(executable, subprocess.list2cmdline([executable, *args[1:]]),
                                     None, None, True, CREATE_SUSPENDED, env, os.fspath(cwd), startup)


def run_command(args, *, cwd, timeout, env):
    if os.name != "nt":
        raise RuntimeError("Publication process containment requires Windows")
    import _winapi

    deadline = time.monotonic() + timeout
    api = kernel()
    with ExitStack() as owned:
        job = checked(api.CreateJobObjectW(None, None))
        owned.callback(api.CloseHandle, job)
        limits = Limits(flags=0x2000)  # KILL_ON_JOB_CLOSE; no breakaway permission.
        checked(api.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
        stdin = owned.enter_context(open(os.devnull, "rb"))
        out = owned.enter_context(tempfile.TemporaryFile())
        err = owned.enter_context(tempfile.TemporaryFile())
        if time.monotonic() >= deadline:
            raise subprocess.TimeoutExpired(args, timeout)
        process, thread, _, _ = create_suspended(args, cwd, env, (stdin, out, err))
        owned.callback(_winapi.CloseHandle, process)
        owned.callback(_winapi.CloseHandle, thread)
        assigned = False
        try:
            checked(api.AssignProcessToJobObject(job, process))
            assigned = True
            if time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(args, timeout)
            if api.ResumeThread(thread) != 1:
                raise RuntimeError("Cannot resume the contained publication process")
            wait_ms = math.ceil(max(0, deadline - time.monotonic()) * 1000)
            if _winapi.WaitForSingleObject(process, wait_ms) == _winapi.WAIT_TIMEOUT:
                raise subprocess.TimeoutExpired(args, timeout)
            returncode = _winapi.GetExitCodeProcess(process)
        finally:
            if assigned:
                stop_job(api, job)
            else:
                try:
                    _winapi.TerminateProcess(process, 124)
                except OSError as exc:
                    raise RuntimeError("Suspended publication process termination is UNKNOWN; do not retry") from exc
            try:
                finished = _winapi.WaitForSingleObject(process, 5000)
            except OSError as exc:
                raise RuntimeError("Owned publication process termination is UNKNOWN; do not retry") from exc
            if finished != _winapi.WAIT_OBJECT_0:
                raise RuntimeError("Owned publication process termination is UNKNOWN; do not retry")
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(args, returncode, out.read(), err.read())
