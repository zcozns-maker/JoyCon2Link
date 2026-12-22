"""Dry run for multiple players. Session only, never publishes inputs."""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)
from joycon2link.output.roster import Roster, token


class RosterDialog(QDialog):
    def __init__(self, hub, parent=None):
        super().__init__(parent)
        self.hub = hub
        self.plan = Roster()
        self.names, self.models = {}, {}
        self.setWindowTitle("Player planner")
        self.resize(610, 330)
        layout = QVBoxLayout(self)
        note = QLabel("Simulation only. Plan up to four players and check wake order. "
                      "Assign a pad or two opposite Joy-Con hands. Offline slots stay reserved "
                      "until cleared. Closing this window discards the plan.")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.lines = [QLabel() for _ in self.plan.players]
        for line in self.lines:
            layout.addWidget(line)
        self.player, self.first, self.second = QComboBox(), QComboBox(), QComboBox()
        self.player.addItems([f"P{i+1}" for i in range(len(self.lines))])
        row = QHBoxLayout()
        for combo in [self.player, self.first, self.second]:
            row.addWidget(combo)
        layout.addLayout(row)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        actions = QHBoxLayout()
        for title, fn in [("Assign", self.assign), ("Clear player", self.clear), ("Fill open slots", self.fill)]:
            button = QPushButton(title)
            button.clicked.connect(fn)
            actions.addWidget(button)
        layout.addLayout(actions)
        self.online = None
        self.refresh()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(500)
        self.finished.connect(lambda _: self.timer.stop())

    def refresh(self):
        live = {token(r["address"]): r for r in self.hub.snapshot().controllers if r["connected"]}
        if self.online != set(live):
            self.online = set(live)
            for key, row in live.items():
                self.names.setdefault(key, f"{len(self.names)+1}. {row['label']}")
                self.models[key] = row["model"]
            for combo, prompt in [(self.first, "Controller"), (self.second, "Optional hand")]:
                old = combo.currentData()
                combo.clear()
                combo.addItem(prompt, None)
                for key in live:
                    combo.addItem(self.names[key], key)
                combo.setCurrentIndex(max(0, combo.findData(old)))
        for i, state in enumerate(self.plan.status(self.online)):
            names = " + ".join(self.names[k] for k in self.plan.players[i])
            self.lines[i].setText(f"P{i+1}   {state}   {names}")

    def assign(self):
        keys = tuple(k for k in (self.first.currentData(), self.second.currentData()) if k)
        if not keys:
            self.notice.setText("Choose a connected controller.")
            return
        try:
            self.plan = self.plan.set_player(self.player.currentIndex(), keys, self.models)
            self.notice.clear()
            self.refresh()
        except ValueError as e:
            self.notice.setText(str(e))

    def clear(self):
        self.plan = self.plan.set_player(self.player.currentIndex(), (), self.models)
        self.notice.clear()
        self.refresh()

    def fill(self):
        self.plan = self.plan.fill(self.online)
        self.notice.setText("Each additional hand uses a separate slot. Assign a pair first to keep it together.")
        self.refresh()


def open_planner(parent):
    dialog = RosterDialog(parent.hub, parent)
    dialog.exec()
    dialog.deleteLater()
