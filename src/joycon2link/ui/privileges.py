"""Optional Steam elevation matching. Never modify Steam or skip UAC."""
import ctypes
from ctypes import wintypes as wt
import subprocess
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QLabel, QMessageBox
from joycon2link.input.hidhide_auto import is_elevated
from joycon2link.output.steam_watch import process_id
from joycon2link.ui.restart import relaunch_command


def elevated(pid):
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    a = ctypes.WinDLL("advapi32", use_last_error=True)
    k.OpenProcess.restype = wt.HANDLE
    k.CloseHandle.argtypes = [wt.HANDLE]
    a.OpenProcessToken.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE)]
    process = k.OpenProcess(0x1000, False, pid)
    if not process:
        return None
    token = wt.HANDLE()
    try:
        if not a.OpenProcessToken(process, 8, ctypes.byref(token)):
            return None
        value, length = wt.DWORD(), wt.DWORD()
        if a.GetTokenInformation(token, 20, ctypes.byref(value), ctypes.sizeof(value), ctypes.byref(length)):
            return bool(value.value)
        return None
    finally:
        if token.value:
            k.CloseHandle(token)
        k.CloseHandle(process)


def match_state():
    pid = process_id("steam.exe")
    if not pid:
        return 0, "Steam is closed.", False
    level = elevated(pid)
    if level is None:
        return pid, "Steam privilege level unavailable.", False
    if level == is_elevated():
        return pid, "Steam and JC2L have matching privileges.", False
    if level:
        return pid, "Steam is elevated. Joy-Con Home may not open the overlay.", True
    return pid, "JC2L is elevated and Steam is running normally.", False


def privilege_settings(form, hub, parent):
    if sys.platform != "win32":
        return
    label = QLabel(match_state()[1])
    label.setWordWrap(True)
    timer = QTimer(label)
    timer.timeout.connect(lambda: label.setText(match_state()[1]))
    timer.start(10000)
    form.addRow("Steam privileges", label)
    choice = QComboBox()
    for name, value in (("Ask me", "ask"), ("Keep running normally", "keep"),
                        ("Request administrator on startup", "elevate")):
        choice.addItem(name, value)
    choice.setCurrentIndex(max(0, choice.findData(hub.cfg.steam_privilege)))
    def update():
        hub.cfg.steam_privilege = choice.currentData()
        hub.save_config_now()
        if parent is not None:
            parent._steam_checked = 0
    choice.currentIndexChanged.connect(update)
    form.addRow("When Steam is elevated", choice)


def restart_elevated():
    cmd = relaunch_command()
    shell = ctypes.WinDLL("shell32").ShellExecuteW
    shell.restype = ctypes.c_ssize_t
    shell.argtypes = [wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, ctypes.c_int]
    return shell(None, "runas", cmd[0], subprocess.list2cmdline(cmd[1:]), None, 1) > 32


def monitor(window):
    if sys.platform != "win32" or QApplication.platformName() == "offscreen" or is_elevated():
        return
    window._steam_checked = 0
    def check():
        if not window.isVisible() or QApplication.activeModalWidget() or window._quitting:
            return
        cfg = window.hub.cfg
        if cfg.steam_privilege == "keep":
            return
        pid, message, offer = match_state()
        if not offer or pid == window._steam_checked:
            return
        window._steam_checked = pid
        # Always ask during an active session, even with a saved startup choice.
        if cfg.steam_privilege == "ask" or any(x.connected for x in list(window.hub.controllers.values())):
            dialog = QMessageBox(window)
            dialog.setWindowTitle("Steam overlay")
            dialog.setText(message + " Restart JC2L as administrator? Controllers will disconnect briefly.")
            remember = QCheckBox("Remember my choice")
            dialog.setCheckBox(remember)
            dialog.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            dialog.setDefaultButton(QMessageBox.No)
            answer = dialog.exec()
            if answer != QMessageBox.Yes:
                if remember.isChecked():
                    cfg.steam_privilege = "keep"
                    window.hub.save_config_now()
                return
            if remember.isChecked():
                cfg.steam_privilege = "elevate"
                window.hub.save_config_now()
        if restart_elevated():
            window.shutdown()
        else:
            window.hub.set_banner("Restart cancelled or unavailable. JC2L is still running normally.")
    window._steam_timer = QTimer(window)
    window._steam_timer.timeout.connect(check)
    window._steam_timer.start(5000)
