"""Bounded trusted harness subprocesses; no model-controlled executable or shell."""

import ctypes
import os
import signal
import subprocess
import threading
import time


class ProcessSetupError(RuntimeError):
    status_code = 400


class ProcessTree:
    def __init__(self, process):
        self.process, self.job = process, None
        if os.name != "nt":
            return
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64),
                        ("flags", wintypes.DWORD), ("min_working", ctypes.c_size_t),
                        ("max_working", ctypes.c_size_t), ("active_limit", wintypes.DWORD),
                        ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD), ("scheduling", wintypes.DWORD)]

        class IO(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in ("read_ops", "write_ops", "other_ops", "read_bytes", "write_bytes", "other_bytes")]

        class Extended(ctypes.Structure):
            _fields_ = [("basic", Basic), ("io", IO), ("process_memory", ctypes.c_size_t),
                        ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel.CreateJobObjectW.restype = wintypes.HANDLE
        kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        job = kernel.CreateJobObjectW(None, None)
        limits = Extended()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not job or not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)) or not kernel.AssignProcessToJobObject(job, wintypes.HANDLE(int(process._handle))):
            if job:
                kernel.CloseHandle(job)
            process.kill()
            process.wait()
            raise ProcessSetupError("Native process containment is unavailable")
        self.job, self.kernel = job, kernel

    def close(self):
        if self.job:
            self.kernel.CloseHandle(self.job)
            self.job = None
        elif os.name != "nt":
            try:
                os.killpg(self.process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait(timeout=10)


def bounded_query(argv, payload, *, cwd, env, guard, timeout=90, max_output=2_000_000):
    try:
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, shell=False, start_new_session=os.name != "nt",
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        raise ProcessSetupError("Native worker could not start") from None
    # The worker blocks on stdin until attached; it cannot start descendants beforehand.
    try:
        tree = ProcessTree(process)
    except BaseException:
        process.stdin.close()
        process.stdout.close()
        raise
    output = bytearray()
    overflow = threading.Event()

    def drain():
        while chunk := process.stdout.read(65536):
            available = max_output - len(output)
            output.extend(chunk[:available])
            if len(chunk) > available:
                overflow.set()
                process.kill()
                break

    reader = threading.Thread(target=drain, daemon=True, name="torus-native-output")
    try:
        reader.start()
        process.stdin.write(payload)
        process.stdin.close()
        deadline = time.monotonic() + timeout
        while process.poll() is None:
            guard()
            if time.monotonic() >= deadline:
                raise RuntimeError("Native harness timed out; usage requires reconciliation")
            time.sleep(.1)
        reader.join(timeout=5)
        if reader.is_alive() or overflow.is_set() or process.returncode:
            raise RuntimeError("Native harness failed or exceeded its protocol output bound")
        return bytes(output)
    finally:
        tree.close()
        reader.join(timeout=5)
        process.stdout.close()
        if not process.stdin.closed:
            process.stdin.close()
