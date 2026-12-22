"""When to offer the virtual Xbox 360 pad while Lichii Direct is also on.

Lichii gets the Joy-Cons natively through Lichii Direct. A virtual Xbox pad as
well can give Lichii double input if its player 1 is bound to that pad. The
default ("auto") offers the pad only while Steam is running, which is when
Steam and Steam games need it. "on" always offers it, "off" never does.
Without Lichii Direct the pad is always offered.
"""

from __future__ import annotations

import logging
import sys
import threading

log = logging.getLogger(__name__)
MODES = ("auto", "on", "off")


def virtual_pad_allowed(direct_active: bool, mode: str, steam: bool) -> bool:
    if not direct_active:
        return True
    if mode == "on":
        return True
    if mode == "off":
        return False
    return steam


def process_running(name: str) -> bool:
    return bool(process_id(name))


def process_id(name: str) -> int:
    return next((pid for pid, image in (process_images() or ()) if image.casefold() == name.casefold()), 0)


def process_images():
    """One Windows snapshot. None means unknown, never infer exit from a failed read."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class Entry(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        snap = k32.CreateToolhelp32Snapshot(0x2, 0)
        if not snap or snap == wintypes.HANDLE(-1).value:
            return None
        try:
            entry = Entry()
            entry.dwSize = ctypes.sizeof(Entry)
            ok = k32.Process32FirstW(snap, ctypes.byref(entry))
            images = []
            while ok:
                images.append((entry.th32ProcessID, entry.szExeFile))
                ok = k32.Process32NextW(snap, ctypes.byref(entry))
            if ctypes.get_last_error() == 18 and images:  # ERROR_NO_MORE_FILES
                return images
        finally:
            k32.CloseHandle(snap)
    except Exception:
        log.debug("process scan failed", exc_info=True)
    return None


def steam_running() -> bool:
    return process_running("steam.exe")


class SteamWatch:
    """Polls for steam.exe every few seconds on a daemon thread."""

    def __init__(self, probe=steam_running, interval_s: float = 3.0):
        self.probe = probe
        self.interval_s = interval_s
        self.running = bool(probe())
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="Steam watch")

    def start(self) -> "SteamWatch":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_s):
            now = bool(self.probe())
            if now != self.running:
                log.info("Steam %s", "started" if now else "closed")
            self.running = now
