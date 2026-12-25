"""Persistent device cards and user-initiated Windows pairing."""
import ctypes as c
from functools import partial
import os
import sys
from queue import Queue, Empty
from threading import Thread
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFrame, QScrollArea,
                               QPushButton, QLabel, QComboBox, QMessageBox, QCheckBox)
from joycon2link.config import resource_root
from joycon2link.devices import devices, forget
from joycon2link.ble.address import guard_key


def windows_call(endpoint=None):
    dll = c.CDLL(str(resource_root() / "native" / "jc2l_gamepads.dll"))
    if endpoint:
        dll.pair_selected.argtypes = [c.c_wchar_p]
        code = dll.pair_selected(endpoint)
        if code:
            return [], f"Windows pairing failed ({code}). Check pairing mode and retry."
        return [], "Windows paired the device. Press a button to start input."
    result = {}
    report = c.CFUNCTYPE(None, c.c_wchar_p, c.c_wchar_p, c.c_int)
    dll.discover.argtypes = [report]
    count = dll.discover(report(lambda key, label, le: result.update({key: (label, le)})))
    if count <= 0:
        return [], "No Windows Bluetooth radio responded. Dedicated WinUSB adapters are separate."
    rows = [(label + (" • BLE" if le else " • Bluetooth"), key) for key,(label,le) in result.items()]
    return sorted(rows), ("Select your controller. Windows may ask for confirmation." if rows else
                          "No new devices found. Put the controller in pairing mode and scan again.")


def pairing_job(out, endpoint):
    try:
        out.put(windows_call(endpoint))
    except Exception as exc:
        out.put(([], f"Bluetooth pairing is unavailable ({type(exc).__name__})."))


def line(text):
    label = QLabel()
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setText(text)
    return label


class DevicesPage(QWidget):
    def __init__(self, hub, parent=None):
        super().__init__(parent)
        self.hub = hub
        self.results = Queue()
        self.current = None
        layout = QVBoxLayout(self)
        layout.addWidget(line("Use Joy-Con pairing for Switch 2 controllers. For other Bluetooth pads, select Scan and choose your device. USB receivers pair using their own controls."))
        row = QHBoxLayout()
        joy = QPushButton("Pair Joy-Con 2")
        joy.clicked.connect(lambda: self.begin_joy(""))
        row.addWidget(joy)
        self.scan = QPushButton("Scan Windows Bluetooth")
        self.scan.clicked.connect(lambda: self.start(None))
        self.options = QComboBox()
        self.options.setMinimumWidth(150)
        self.pair = QPushButton("Pair selected")
        self.pair.clicked.connect(lambda: self.start(self.options.currentData()))
        self.pair.setEnabled(False)
        for widget in (self.scan, self.options, self.pair):
            widget.setVisible(sys.platform == "win32")
            row.addWidget(widget)
        layout.addLayout(row)
        self.message = line("Wake a remembered pad with a regular button. Disconnect keeps its pairing.")
        layout.addWidget(self.message)
        self.sdl = QCheckBox("Use SDL3 for additional supported gamepads")
        self.sdl.setChecked(hub.cfg.sdl_enabled)
        self.sdl.toggled.connect(self.toggle_sdl)
        from .pad_trial import open_trial
        compare = QPushButton("Compare controllers")
        compare.clicked.connect(lambda: open_trial(self))
        features = QHBoxLayout()
        features.addWidget(self.sdl)
        features.addWidget(compare)
        from .roster import open_planner
        planner = QPushButton("Plan players")
        planner.clicked.connect(lambda: open_planner(self))
        features.addWidget(planner)
        layout.addLayout(features)
        self.sdl_status = line("")
        layout.addWidget(self.sdl_status)
        self.blocked = QComboBox()
        layout.addWidget(self.blocked)
        self.restore = QPushButton("Allow selected device again")
        self.restore.clicked.connect(self.allow_previous)
        layout.addWidget(self.restore)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        layout.addWidget(self.scroll, 1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(600)
        self.refresh()

    def begin_joy(self, address):
        self.hub.request_pair(address)
        self.message.setText("Hold SYNC until the LEDs search. Pairing is open for 90 seconds. This can change the controller’s paired host.")

    def toggle_sdl(self, value):
        self.hub.cfg.sdl_enabled = value
        self.hub.save_config_now()

    def allow_previous(self):
        address = self.blocked.currentText()
        if not address:
            return
        self.hub.cfg.ignored_devices.discard(address)
        self.hub.save_config_now()
        self.message.setText("Device allowed again. For a Joy-Con, use Pair Joy-Con 2.")

    def start(self, endpoint):
        if endpoint and QMessageBox.question(self, "Pair device", f"Pair {self.options.currentText()} with Windows?",
                                             QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        self.options.clear()
        self.scan.setEnabled(False)
        self.pair.setEnabled(False)
        self.message.setText("Waiting for Windows confirmation…" if endpoint else "Scanning for nearby devices…")
        Thread(target=pairing_job, args=(self.results, endpoint), daemon=True).start()

    def refresh(self):
        try:
            rows, message = self.results.get_nowait()
        except Empty:
            pass
        else:
            self.message.setText(message)
            for label, key in rows:
                self.options.addItem(label, key)
            self.scan.setEnabled(True)
            self.pair.setEnabled(bool(rows))
        self.restore.setVisible(bool(self.hub.cfg.ignored_devices))
        self.sdl_status.setText(getattr(self.hub, "sdl_status", ""))
        blocked = sorted(self.hub.cfg.ignored_devices)
        if blocked != [self.blocked.itemText(i) for i in range(self.blocked.count())]:
            self.blocked.clear()
            self.blocked.addItems(blocked)
        self.blocked.setVisible(bool(blocked))
        self.restore.setVisible(bool(blocked))
        rows = devices(self.hub)
        if rows == self.current:
            return
        self.current = rows
        cards = QWidget()
        layout = QVBoxLayout(cards)
        if not rows:
            layout.addWidget(line("No saved controllers yet. Once input is received, the pad will appear here."))
        for address, name, kind, state, online in rows:
            frame = QFrame()
            frame.setObjectName("card")
            row = QHBoxLayout(frame)
            label = line(f"{name}   •   {kind}\n{state}")
            label.setToolTip(address)
            row.addWidget(label, 1)
            def add(text, action, row=row):
                b = QPushButton(text)
                b.clicked.connect(lambda _checked=False, fn=action: fn())
                row.addWidget(b)
            if kind == "Bluetooth":
                if online:
                    add("Disconnect", partial(self.disconnect_pad, address))
                else:
                    add("Reconnect", partial(self.resume, address))
                    add("Re-pair", partial(self.begin_joy, address))
            elif not online and sys.platform == "win32":
                add("Scan Bluetooth", lambda: self.start(None) if self.scan.isEnabled() else None)
            add("Forget", partial(self.remove, address, kind, name))
            layout.addWidget(frame)
        layout.addStretch()
        old = self.scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        self.scroll.setWidget(cards)

    def disconnect_pad(self, address):
        self.hub.release_link(address)

    def resume(self, address):
        with self.hub._lock:
            self.hub._idle_disconnected.pop(guard_key(address), None)
        if self.hub.on_link_resume:
            self.hub.on_link_resume(address)
        self.message.setText("Press a button to wake the controller. UCL is listening.")

    def remove(self, address, kind, name):
        if QMessageBox.question(self, "Forget controller",
            f"Remove {name} from UCL and stop automatic connections? This keeps Windows pairing and calibration.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes:
            forget(self.hub, address, kind)
            self.refresh()
