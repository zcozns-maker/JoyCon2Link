"""One optional watcher on the main Emulators tab, independent of the selected guide."""
import sys
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QInputDialog
from joycon2link.output.focus import foreground_exe
from joycon2link.output.steam_watch import process_images
from joycon2link.setup.auto_output import Session, detect
from joycon2link.setup.discovery import NAMES


class AutoOutput:
    def __init__(self, page, box, storage=None):
        self.page = page
        self.session = Session(page.hub)
        self.store = storage if storage is not None else QSettings("JoyCon2Link", "EmulatorOutput-v1")
        self.enabled = QCheckBox("Auto-switch output")
        self.enabled.setToolTip("Check running emulator names on this PC. No settings files are edited.")
        self.policy = QComboBox()
        self.status = QLabel()
        self.status.setWordWrap(True)
        row = QHBoxLayout()
        row.addWidget(self.enabled)
        row.addWidget(QLabel("Selected emulator"))
        row.addWidget(self.policy, 1)
        box.addLayout(row)
        box.addWidget(self.status)
        self.source = QPushButton("Direct input - Joy-Con hands")
        self.source.setToolTip("For this session only. One full pad uses both hands. Bind UCL Direct Dual in the emulator.")
        self.source.clicked.connect(self.choose_source)
        box.addWidget(self.source)
        self.timer = QTimer(page)
        self.timer.setInterval(1200)
        self.timer.timeout.connect(self.poll)
        page.emulator.currentTextChanged.connect(self.select)
        self.policy.currentIndexChanged.connect(self.save)
        self.select(page.emulator.currentText())
        if sys.platform != "win32":
            self.enabled.setEnabled(False)
            self.policy.setEnabled(False)
            self.status.setText("Automatic switching currently requires Windows.")
            return
        self.enabled.setChecked(self.store.value("enabled", False, type=bool))
        self.enabled.toggled.connect(self.toggle)
        if self.enabled.isChecked():
            self.timer.start()
            self.status.setText("Waiting for an emulator.")
        else:
            self.status.setText("Off. Your current output stays in use.")

    def choose_source(self):
        hub = self.page.hub
        session = hub.direct
        slot = 0
        if self.page.emulator.currentText() == "Eglantine" and getattr(session, "target", "") == "Eglantine":
            labels = {r["address"]: r["label"] for r in hub.snapshot().controllers if r["connected"]}
            players = ["P1 - " + (labels.get(hub.direct_source, "Disconnected") if hub.direct_source else "Joy-Con hands")]
            assigned = {n: labels.get(a, "Disconnected") for a, n in session.slots.items()}
            players.extend(f"P{i+1} - {assigned.get(i, 'Free')}" for i in range(1, 4))
            player, ok = QInputDialog.getItem(self.page, "Eglantine Direct",
                "P2-P4 require Preview 11. Assignments last until Direct stops.", players, 0, False)
            if not ok:
                return
            slot = players.index(player)
        choices = {"Free this slot" if slot else "Joy-Con hands": ""}
        for r in hub.snapshot().controllers:
            if r["connected"] and r["model"] in ("pro","gamecube"):
                choices[f"{len(choices)}. {r['label']}"] = r["address"]
        current = next((a for a, n in session.slots.items() if n == slot), "") if slot else hub.direct_source
        prompt = (f"Bind UCL Direct P{slot+1} in Eglantine." if slot else
                  "One full pad replaces both hands until changed or restarted.")
        name, ok = QInputDialog.getItem(self.page, "Direct input", prompt, list(choices),
            list(choices.values()).index(current) if current in choices.values() else 0, False)
        if ok:
            try:
                if slot:
                    hub.assign_direct_slot(slot, choices[name], session)
                    self.status.setText(f"P{slot+1} - {name}")
                    return
                hub.select_direct_source(choices[name])
                self.source.setText("Direct input - " + name)
            except ValueError as exc:
                self.status.setText(str(exc))

    def select(self, name):
        self.source.setVisible(name in ("Eden","Eglantine","Lichii"))
        self.policy.blockSignals(True)
        self.policy.clear()
        if name in NAMES:
            self.policy.addItem("Automatic · " + ("Direct" if name == "Lichii" else "Universal"), "auto")
            if name in ("Eden","Eglantine"):
                self.policy.addItem("Direct - requires patched build", "direct")
            self.policy.addItem("Universal · manual output", "universal")
            self.policy.addItem("Keep my original output", "keep")
            self.policy.setCurrentIndex(max(0, self.policy.findData(self.store.value("apps/"+name, "auto"))))
        else:
            self.policy.addItem("Guide only")
        self.policy.setEnabled(sys.platform == "win32" and name in NAMES)
        self.policy.blockSignals(False)

    def save(self):
        name = self.page.emulator.currentText()
        if name in NAMES:
            self.store.setValue("apps/"+name, self.policy.currentData())

    def toggle(self, on):
        self.store.setValue("enabled", on)
        if on:
            self.timer.start()
            self.status.setText("Waiting for an emulator.")
        else:
            self.timer.stop()
            text, _ = self.session.update("", stop=True)
            self.status.setText("Off. " + ("Could not restore. " + text if self.session.active else "Using your current output."))
            self.page.update_plan()

    def poll(self):
        if QApplication.activeModalWidget() is not None:
            return
        target = detect(process_images(), foreground_exe(), self.session.active)
        pref = self.store.value("apps/"+target, "auto") if target else "auto"
        old = self.page.hub.direct
        text, paused = self.session.update(target, pref)
        if paused:
            self.enabled.setChecked(False)
        if self.page.hub.direct is not old:
            self.page.update_plan()
        self.status.setText(text)
