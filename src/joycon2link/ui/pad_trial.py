import json
import time
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QHBoxLayout, QLabel,
                               QPlainTextEdit, QPushButton, QVBoxLayout)
from joycon2link.diag.pad_trial import Trial, identity, route, summary


class PadTrial(QDialog):
    def __init__(self, hub, parent=None):
        super().__init__(parent)
        self.hub = hub
        self.trial = None
        self.history = []
        self.names = {}
        self.setWindowTitle("Compare controllers")
        self.resize(650, 520)
        layout = QVBoxLayout(self)
        hint = QLabel("Choose a connected pad. Move both sticks, squeeze triggers, tilt and briefly hold "
                      "each button. Disconnect and wake it. Stop to save a comparison in this window. "
                      "Repeat after switching modes. Sampled every 50 ms, so quick taps can be missed. "
                      "Rolling gap statistics can include earlier reports.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.pads = QComboBox()
        self.refresh = QPushButton("Refresh")
        self.refresh.clicked.connect(self.populate)
        self.toggle = QPushButton("Start")
        self.toggle.clicked.connect(self.change)
        row = QHBoxLayout()
        for w in (self.pads, self.refresh, self.toggle):
            row.addWidget(w)
        layout.addLayout(row)
        self.results = QPlainTextEdit()
        self.results.setReadOnly(True)
        layout.addWidget(self.results)
        self.copy = QPushButton("Copy results without device addresses")
        self.copy.setEnabled(False)
        self.copy.clicked.connect(self.copy_results)
        layout.addWidget(self.copy)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.finished.connect(lambda _: self.timer.stop())
        self.populate()

    def populate(self):
        self.pads.clear()
        for row in self.hub.snapshot().controllers:
            if row["connected"]:
                self.pads.addItem(f"{self.pads.count()+1}. {row['label']} ({route(row)})", identity(row))
        if self.pads.count():
            self.pads.setCurrentIndex(0)
        self.toggle.setEnabled(bool(self.pads.count()))
        self.pads.setPlaceholderText("Wake a pad and refresh")

    def change(self):
        if self.trial:
            self.timer.stop()
            self.tick()
            self.history = [*self.history[-1:], self.report()]
            self.trial = None
            self.toggle.setText("Start comparison")
            self.refresh.setEnabled(True)
            self.pads.setEnabled(True)
            self.populate()
            self.render()
            return
        for row in self.hub.snapshot().controllers:
            if row["connected"] and identity(row) == self.pads.currentData():
                from .profiles import names_for
                self.names = names_for(self.hub, row)
                self.trial = Trial.begin(row, time.monotonic())
                self.toggle.setText("Stop")
                self.refresh.setEnabled(False)
                self.pads.setEnabled(False)
                self.copy.setEnabled(True)
                self.timer.start(50)
                self.render()
                return
        self.populate()

    def tick(self):
        if self.trial:
            self.trial.observe(self.hub.snapshot().controllers)
            self.render()

    def report(self):
        report = self.trial.report(time.monotonic())
        report["buttons"] = [self.names.get(name, name) for name in report["buttons"]]
        return report

    def reports(self):
        return [*self.history[-1:], self.report()] if self.trial else self.history

    def render(self):
        text = "\n\n".join(summary(r) for r in self.reports())
        if self.results.toPlainText() != text:
            self.results.setPlainText(text)

    def copy_results(self):
        QApplication.clipboard().setText(json.dumps(self.reports(), indent=2, ensure_ascii=False))


def open_trial(parent):
    dialog = PadTrial(parent.hub, parent)
    dialog.exec()
    dialog.deleteLater()
