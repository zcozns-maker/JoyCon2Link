from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QPushButton, QLabel, QComboBox,
    QFileDialog, QMessageBox, QCheckBox)
from joycon2link.setup.emulator_edits import FILES, SWITCH, preview, restore, apply


class MappingDialog(QDialog):
    def __init__(self, hub, app, player, parent=None):
        super().__init__(parent)
        self.hub, self.app, self.player = hub, app, player
        self.setWindowTitle(f"{app} · experimental setup")
        self.resize(530, 300)
        self.path = None
        layout = QVBoxLayout(self)
        hint = ("Use Manual mode. Choose this emulator's qt-config.ini. The file name alone cannot "
                "identify the emulator. Joined hands update P1. Split updates both players. "
                "Motion only keeps your buttons, sticks and controller type."
                if app in SWITCH else "Retarget the selected player's existing bindings. Choose the device index "
                "shown by the emulator. A profile with no controller mapping needs manual setup first.")
        self.info = QLabel("Close the emulator and start with a disposable copy. " + hint +
                           " Each confirmed edit saves a full backup alongside the file. Keep it private.")
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.pick = QPushButton("Choose " + FILES[app])
        self.pick.clicked.connect(self.browse)
        layout.addWidget(self.pick)
        self.path_label = QLabel("No file selected")
        self.path_label.setWordWrap(True)
        self.path_label.setTextFormat(Qt.PlainText)
        layout.addWidget(self.path_label)
        self.target_player = QComboBox()
        if app not in SWITCH:
            for slot in range(1, 5):
                self.target_player.addItem(f"Player {slot}", slot)
            self.target_player.setCurrentIndex(player - 1)
            layout.addWidget(self.target_player)
        self.index = QComboBox()
        self.index.addItem("Choose device index")
        for i in range(4):
            self.index.addItem(f"Device {i}", i)
        self.motion = QCheckBox("Motion only (keep existing button bindings)")
        self.motion.setChecked(True)
        layout.addWidget(self.index)
        layout.addWidget(self.motion)
        self.index.setVisible(app not in SWITCH)
        self.motion.setVisible(app in SWITCH)
        for label, rollback in (("Review mapping", False), ("Review restore", True)):
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, undo=rollback: self.review(undo))
            layout.addWidget(button)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.PlainText)
        layout.addWidget(self.message)

    def browse(self):
        name, _ = QFileDialog.getOpenFileName(self, "Choose the settings file", "",
                                              f"{self.app} settings ({FILES[self.app]})")
        if name:
            self.path = Path(name)
            self.path_label.setText(name)
            self.message.clear()

    def review(self, undo=False):
        if not self.path:
            self.browse()
            if not self.path:
                return
        try:
            if undo:
                name, _ = QFileDialog.getOpenFileName(self, "Choose the matching UCL backup",
                    str(self.path.parent), "UCL backup (*.ucl-*.bak)")
                if not name:
                    return
                change = restore(self.app, self.path, name)
            else:
                index = 0 if self.app in SWITCH else self.index.currentData()
                player = self.player if self.app in SWITCH else self.target_player.currentData()
                change = preview(self.app, self.path, player, index, self.hub.cfg,
                                 self.hub.profile_snapshot(), self.motion.isChecked())
            if change.before == change.after:
                self.message.setText("Already configured. No changes.")
                return
            prompt = QMessageBox(self)
            prompt.setWindowTitle("Confirm settings change")
            prompt.setTextFormat(Qt.PlainText)
            prompt.setText(f"{self.app}\n{self.path}\n\n{change.description}\n\n"
                           "Is the emulator closed and ready for this change?")
            prompt.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            prompt.setDefaultButton(QMessageBox.No)
            if prompt.exec() != QMessageBox.Yes:
                self.message.setText("Cancelled. No changes.")
                return
            backup = apply(change)
            self.message.setText(f"Saved. Backup file\n{backup}")
        except (OSError, ValueError) as exc:
            self.message.setText(f"No settings applied. {exc}")
