from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFormLayout, QHBoxLayout,
                               QLabel, QPlainTextEdit, QPushButton, QVBoxLayout)
from joycon2link.setup.console_profiles import PROFILES, plan
from joycon2link.diag.dsu_check import LocalCheck


class ConsoleSetup(QDialog):
    def __init__(self, hub, initial, parent=None):
        super().__init__(parent)
        self.hub, self.check = hub, None
        self.resize(580, 520)
        self.setWindowTitle("Console setup")
        box = QVBoxLayout(self)
        label = QLabel("Experimental guides. Check the output and test each feature in your emulator. "
                       "This window leaves emulator settings unchanged.")
        label.setWordWrap(True)
        box.addWidget(label)
        form = QFormLayout()
        self.system, self.emulator, self.player = QComboBox(), QComboBox(), QComboBox()
        self.system.addItems([p.system for p in PROFILES])
        self.player.addItems(["Player 1", "Player 2"])
        form.addRow("System", self.system)
        form.addRow("Emulator", self.emulator)
        form.addRow("Test", self.player)
        box.addLayout(form)
        self.body = QPlainTextEdit()
        self.body.setReadOnly(True)
        box.addWidget(self.body)
        self.status = QLabel()
        self.status.setWordWrap(True)
        box.addWidget(self.status)
        row = QHBoxLayout()
        self.probe = QPushButton("Check local DSU")
        self.probe.clicked.connect(self.start_check)
        row.addWidget(self.probe)
        refresh = QPushButton("Refresh inputs")
        refresh.clicked.connect(self.update_plan)
        row.addWidget(refresh)
        copy = QPushButton("Copy steps")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(self.body.toPlainText()))
        row.addWidget(copy)
        box.addLayout(row)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.finished.connect(lambda _: self.stop_check())
        self.system.currentIndexChanged.connect(self.select)
        self.player.currentIndexChanged.connect(self.update_plan)
        self.emulator.currentIndexChanged.connect(self.update_plan)
        self.select()
        self.emulator.setCurrentText(initial)

    def select(self):
        self.emulator.blockSignals(True)
        self.emulator.clear()
        self.emulator.addItems(PROFILES[self.system.currentIndex()].apps)
        self.emulator.blockSignals(False)
        self.update_plan()

    def update_plan(self):
        self.stop_check()
        self.status.clear()
        target = PROFILES[self.system.currentIndex()]
        self.body.setPlainText(plan(target, self.emulator.currentText(), self.player.currentIndex()+1,
                                    self.hub.cfg, self.hub.snapshot().controllers))
        self.probe.setVisible(target.motion)
        self.probe.setEnabled(self.hub.cfg.dsu_enable)

    def start_check(self):
        self.stop_check()
        try:
            self.check = LocalCheck(self.hub.cfg.dsu_host, self.hub.cfg.dsu_port)
        except (OSError, ValueError):
            self.status.setText("Check the DSU port and loopback address.")
            return
        self.status.setText("Checking local DSU...")
        self.timer.start(40)

    def poll(self):
        if self.check:
            result = self.check.poll()
            if result:
                self.status.setText(result)
                self.stop_check()

    def stop_check(self):
        self.timer.stop()
        if self.check:
            self.check.close()
            self.check = None


def open_guides(parent, initial):
    dialog = ConsoleSetup(parent.hub, initial, parent)
    dialog.exec()
    dialog.deleteLater()
