"""Restart JoyCon2Link from its own window (Grip Preview 10).

Only a change of Bluetooth connection still needs a restart. The new process
is started with --wait-for-pid so it waits for this one to exit and release
the single-instance mutex and the radio before it starts its own.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time

WAIT_FLAG = "--wait-for-pid"


def relaunch_command(argv: list[str] | None = None, *, pid: int | None = None,
                     executable: str | None = None, frozen: bool | None = None) -> list[str]:
    argv = list(sys.argv[1:] if argv is None else argv)
    cleaned: list[str] = []
    skip = False
    for arg in argv:
        if skip:
            skip = False
            continue
        if arg == WAIT_FLAG:
            skip = True
            continue
        if arg in ("--skip-setup",):
            continue
        cleaned.append(arg)
    frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    command = [executable or sys.executable]
    if not frozen:
        command += ["-m", "joycon2link"]
    return command + cleaned + [WAIT_FLAG, str(os.getpid() if pid is None else pid)]


def launch_replacement(argv: list[str] | None = None) -> bool:
    """Start the replacement process. The caller then quits normally."""

    command = relaunch_command(argv)
    flags = 0
    if sys.platform == "win32":
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(command, close_fds=True, creationflags=flags)
    except OSError:
        return False
    return True


def take_wait_flag(argv: list[str]) -> int | None:
    """Remove --wait-for-pid N from argv (in place) and return N."""

    if WAIT_FLAG not in argv:
        return None
    index = argv.index(WAIT_FLAG)
    value = argv[index + 1] if index + 1 < len(argv) else ""
    del argv[index : index + 2]
    try:
        return int(value)
    except ValueError:
        return None


def wait_for_exit(pid: int, timeout_s: float = 15.0) -> bool:
    """Wait for the previous JoyCon2Link to exit. True when it is gone."""

    if pid <= 0 or pid == os.getpid():
        return True
    if sys.platform == "win32":
        import ctypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = ctypes.c_void_p
        handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not handle:
            return True
        try:
            return kernel.WaitForSingleObject(ctypes.c_void_p(handle), int(timeout_s * 1000)) == 0
        finally:
            kernel.CloseHandle(ctypes.c_void_p(handle))
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except OSError:
            return True
        time.sleep(0.1)
    return False
