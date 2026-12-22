"""Inspect native Windows pads without injecting them into the virtual pad path."""
import ctypes as c
import sys

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QDialogButtonBox, QLabel,
                                QComboBox, QPushButton, QMessageBox)
from joycon2link.config import resource_root
from joycon2link.input.hid_allow import admit_hid


class Reading(c.Structure):
    _fields_ = [("time", c.c_uint64), ("vid", c.c_uint16), ("pid", c.c_uint16),
                ("buttons", c.c_uint32), ("axes", c.c_float * 6)]


class XState(c.Structure):
    _fields_ = [("seq", c.c_uint32), ("buttons", c.c_uint16), ("lt", c.c_ubyte),
                ("rt", c.c_ubyte), ("sticks", c.c_short * 4)]


def button_names(bits, keys):
    names = {"LS":"L Stick Click", "RS":"R Stick Click"}
    return " ".join(names.get(k, k) for i, k in enumerate(keys.split()) if bits & (1 << i) and k != "-") or "—"


class NativeMonitor:
    def __init__(self):
        self.handle = self.dll = self.xinput = None
        if sys.platform != "win32":
            return
        try:
            native = c.CDLL(str(resource_root() / "native" / "jc2l_gamepads.dll"))
            native.start_monitor.restype = c.c_void_p
            native.sample_pad.argtypes = [c.c_void_p, c.c_uint, c.POINTER(Reading)]
            native.stop_monitor.argtypes = [c.c_void_p]
            native.stop_monitor.restype = None
            self.handle = native.start_monitor()
            self.dll = native
        except (OSError, AttributeError):
            pass
        if not self.handle:
            try:
                self.xinput = c.WinDLL("XInput1_4.dll", winmode=0x800)
            except OSError:
                pass

    def close(self):
        if self.handle:
            self.dll.stop_monitor(self.handle)
            self.handle = None

    def lines(self):
        if self.handle:
            for i in range(16):
                state = Reading()
                status = self.dll.sample_pad(self.handle, i, c.byref(state))
                if status:
                    from joycon2link.input.legends import legends, detect
                    row = dict(vendor=state.vid, product=state.pid, address="sdl:native")
                    labels = legends(row, "xbox" if detect(row) == "generic" else detect(row))
                    order = "PLUS MINUS A B X Y UP DOWN LEFT RIGHT L R STICK_L STICK_R"
                    keys = "  ".join(labels[key] for i, key in enumerate(order.split())
                                     if state.buttons & (1 << i)) or "-"
                    lt, rt, x, y, u, v = state.axes
                    yield (f"GameInput {i+1}   {state.vid:04X}:{state.pid:04X}   {keys}\n"
                           f"L {x:+.2f} {y:+.2f}    R {u:+.2f} {v:+.2f}    LT {lt:.2f}   RT {rt:.2f}")
        elif self.xinput:
            for i in range(4):
                state = XState()
                if not self.xinput.XInputGetState(i, c.byref(state)):
                    keys = button_names(state.buttons, "Up Down Left Right Menu View LS RS LB RB - - A B X Y")
                    yield f"XInput {i+1}   {keys}   LT {state.lt}   RT {state.rt}"
        else:
            yield "Windows gamepad diagnostics unavailable."


def candidates(devices, allowed):
    for item in devices:
        if item.get("usage_page") != 1 or item.get("usage") not in (4, 5):
            continue
        path = item.get("path", "")
        if isinstance(path, bytes):
            path = path.decode(errors="replace")
        pair = (item.get("vendor_id", 0), item.get("product_id", 0))
        if not all(pair) or pair[0] in (0x057E, 0x054C) or admit_hid(*pair, path)[0]:
            continue
        if admit_hid(*pair, path, extra=(pair,))[0]:
            yield pair, str(item.get("product_string") or "Gamepad")


class ReceiverDialog(QDialog):
    def __init__(self, hub, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Windows controller test")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        hint = QLabel("Xbox and receiver pads already available to Windows stay native. This test also sees some virtual pads. No duplicate outputs are created.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.readout = QLabel()
        self.readout.setTextFormat(Qt.PlainText)
        layout.addWidget(self.readout)
        layout.addWidget(QLabel("Optional third-party HID support"))
        self.devices = QComboBox()
        layout.addWidget(self.devices)
        toggle = QPushButton("Enable or remove selected HID model")
        layout.addWidget(toggle)
        def refresh():
            self.devices.clear()
            try:
                import hid
                found = hid.enumerate()
            except (ImportError, OSError):
                found = []
            models = dict.fromkeys(hub.cfg.hid_allow, "Saved model")
            models.update(candidates(found, hub.cfg.hid_allow))
            for pair, name in models.items():
                status = "enabled" if pair in hub.cfg.hid_allow else "available"
                self.devices.addItem(f"{name}  {pair[0]:04X}:{pair[1]:04X} • {status}", pair)
            toggle.setEnabled(bool(models))
            if not models:
                self.devices.addItem("No additional joystick or gamepad interfaces detected")
        def change():
            pair = tuple(self.devices.currentData())
            entries = list(hub.cfg.hid_allow)
            if pair in entries:
                entries.remove(pair)
            else:
                if QMessageBox.question(self, "Enable HID model?",
                    "Try all gamepad interfaces of this model? If the game already sees the controller, this can cause double input.",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                    return
                entries.append(pair)
            hub.cfg.hid_allow = tuple(entries)
            hub.save_config_now()
            refresh()
        toggle.clicked.connect(change)
        refresh()
        self.monitor = NativeMonitor()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_pads)
        self.timer.start(75)
        self.update_pads()
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.finished.connect(self.stop)

    def update_pads(self):
        self.readout.setText("\n\n".join(self.monitor.lines()) or "Waiting for Windows gamepads…")

    def stop(self):
        self.timer.stop()
        self.monitor.close()
