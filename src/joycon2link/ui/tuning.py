"""Health information and optional per-device controls."""
from PySide6.QtWidgets import (QDialog, QFormLayout, QComboBox, QCheckBox, QDoubleSpinBox,
                                QLabel, QDialogButtonBox, QGroupBox, QVBoxLayout)
from PySide6.QtCore import QTimer, QSettings
import json
from joycon2link.input.gyro_aim import AimSettings
from joycon2link.performance import peer_key
from joycon2link.protocol.report import Button


class TuningDialog(QDialog):
    def __init__(self, hub, info, parent=None):
        super().__init__(parent)
        self.hub, self.address = hub, info["address"]
        self.setWindowTitle("Tune • " + info["label"])
        self.setMinimumWidth(430)
        layout = QVBoxLayout(self)
        self.stats = QLabel()
        self.stats.setWordWrap(True)
        layout.addWidget(self.stats)
        self.source = info["source"]
        self.key = None
        self.speed = QComboBox()
        if self.source == "ble" and hub.dedicated and hub.adapter_id:
            self.key = peer_key(hub.adapter_id, self.address)
            self.speed.addItem("Universal • use dongle defaults", "auto")
            self.speed.addItem("Performance • request 7.5 ms", "performance")
            for value in ("11.25", "15", "30"):
                self.speed.addItem(f"Custom • request {value} ms", value)
            choice = hub.cfg.speed_profiles.get(self.key, "auto")
            self.speed.setCurrentIndex(max(0, self.speed.findData(choice)))
            note = QLabel("Saved for this controller and adapter model. Takes effect on reconnect.")
            note.setWordWrap(True)
            layout.addWidget(note)
        else:
            self.speed.addItem("Native • device or system sets the rate")
            self.speed.setEnabled(False)
        layout.addWidget(self.speed)
        if self.source == "hid":
            from .layout_editor import add_layout_button
            add_layout_button(self, layout)
        self.aim = QGroupBox("Gyro aiming • hold to activate")
        self.aim.setCheckable(True)
        previous = hub.aim.get(self.address)
        self.aim.setChecked(previous is not None)
        self.aim.setEnabled(hub.mouse_sink is not None and bool(info.get("motion") or previous))
        layout.addWidget(self.aim)
        form = QFormLayout(self.aim)
        cfg = previous.settings if previous else AimSettings(
            hold=Button.ZR if info.get("model") == "right" else Button.ZL,
            center=Button.STICK_L if info.get("model") == "left" else Button.STICK_R)
        self.presets = QSettings("JoyCon2Link", "AimProfiles")
        self.profile = QComboBox()
        self.profile.setEditable(True)
        self.profile.lineEdit().setMaxLength(64)
        self.profile.lineEdit().setPlaceholderText("Optional game name")
        self.profile.addItem("")
        self.profile.addItems(self.presets.childKeys())
        form.addRow("Game preset", self.profile)
        self.target = QComboBox()
        self.target.addItem("Windows mouse", "mouse")
        self.target.addItem("Virtual right stick (Manual)", "stick")
        self.target.setCurrentIndex(self.target.findData(cfg.target))
        form.addRow("Output", self.target)
        from .profiles import names_for
        names = names_for(hub, info)
        def buttons(value):
            box = QComboBox()
            for name in ("ZL","ZR","L","R","STICK_L","STICK_R","PLUS","MINUS","A","B","X","Y"):
                box.addItem(names[name], int(Button[name]))
            box.setCurrentIndex(box.findData(int(value)))
            return box
        self.hold, self.center = buttons(cfg.hold), buttons(cfg.center)
        form.addRow("Hold", self.hold)
        form.addRow("Also press to center", self.center)
        def number(name, value, lo, hi):
            spin = QDoubleSpinBox()
            spin.setRange(lo, hi)
            spin.setValue(value)
            form.addRow(name, spin)
            return spin
        self.x = number("Horizontal px/degree", cfg.horizontal, .1, 100)
        self.y = number("Vertical px/degree", cfg.vertical, .1, 100)
        self.smooth = number("Smoothing (ms)", cfg.smoothing_ms, 0, 150)
        self.dead = number("Dead zone (degrees/s)", cfg.deadzone, 0, 20)
        self.invert = QCheckBox("Invert vertical")
        self.invert.setChecked(cfg.invert_y)
        form.addRow(self.invert)
        self.profile.activated.connect(self.load_preset)
        hint = QLabel("Aim on one controller at a time. This replaces optical mouse input on the chosen pad until disconnect. Center moves the Windows cursor to the active window’s center. For stick mode use Manual output.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.actions = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.actions.accepted.connect(self.save)
        self.actions.rejected.connect(self.reject)
        layout.addWidget(self.actions)
        self.finished.connect(lambda _: self.timer.stop())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(500)
        self.update_stats()

    def load_preset(self, _index):
        name = self.profile.currentText().strip()
        if not name:
            return
        try:
            values = json.loads(self.presets.value(name, "null"))
            if not isinstance(values, list) or len(values) != 8:
                return
            for box, value in zip((self.hold, self.center, self.target), values):
                index = box.findData(value)
                if index >= 0:
                    box.setCurrentIndex(index)
            for field, value in zip((self.x, self.y, self.smooth, self.dead), values[3:]):
                field.setValue(float(value))
            self.invert.setChecked(bool(values[-1]))
        except (TypeError, ValueError):
            return

    def update_stats(self):
        snap = self.hub.snapshot()
        row = next((r for r in snap.controllers if r["address"] == self.address
                    and r["source"] == self.source and r["connected"]), None)
        ok = row is not None and (not self.aim.isChecked() or self.hold.currentData() != self.center.currentData())
        self.actions.button(QDialogButtonBox.Save).setEnabled(ok)
        if not row:
            self.stats.setText("Controller disconnected or connection changed. Reopen Tune.")
            return
        transport = snap.dongle if self.key else {"usb":"USB grip", "winrt":"Windows Bluetooth",
                                                 "hid":"Windows HID"}.get(self.source, self.source)
        if self.address.startswith("sdl:"):
            self.stats.setText("SDL3 • native connection. The hardware report rate is unknown.")
            return
        interval = row.get("interval_ms")
        active = f" • negotiated {interval:g} ms" if interval else ""
        if self.key and self.key in self.hub.adaptive_rates:
            limit, until = self.hub.adaptive_rates[self.key]
            if until > self.hub.clock():
                active += f" • Auto fallback {limit:g} ms"
        self.stats.setText(f"{transport}{active}\n{row['hz']:.1f} Hz   •   jitter {row['jitter_ms']:.2f} ms\n"
                           f"P99 {row['p99_ms']:.1f} ms   •   max gap {row['max_gap_ms']:.1f} ms\n"
                           f"Bluetooth timeouts this session: {row['timeouts']}")

    def save(self):
        self.update_stats()
        if not self.actions.button(QDialogButtonBox.Save).isEnabled():
            return
        if self.key:
            mode = self.speed.currentData()
            if mode == "auto":
                self.hub.cfg.speed_profiles.pop(self.key, None)
            else:
                self.hub.cfg.speed_profiles[self.key] = mode
            self.hub.adaptive_rates.pop(self.key, None)
            self.hub.save_config_now()
        settings = None
        if self.aim.isChecked():
            settings = AimSettings(Button(self.hold.currentData()), Button(self.center.currentData()),
                                   self.x.value(), self.y.value(), self.smooth.value(),
                                   self.dead.value(), self.invert.isChecked(), self.target.currentData())
        name = self.profile.currentText().strip().replace("/", "-").replace(chr(92), "-")
        if settings and name:
            self.presets.setValue(name, json.dumps([int(settings.hold), int(settings.center),
                settings.target, settings.horizontal, settings.vertical, settings.smoothing_ms,
                settings.deadzone, settings.invert_y]))
        self.hub.set_aim(self.address, settings)
        self.accept()
