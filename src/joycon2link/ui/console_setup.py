from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFormLayout, QHBoxLayout,
                               QLabel, QPlainTextEdit, QPushButton, QVBoxLayout)
from joycon2link.setup.console_profiles import PROFILES, plan
from joycon2link.diag.dsu_check import LocalCheck


class ConsoleSetup(QDialog):
    def __init__(self, hub, initial, parent=None, *, watch=False):
        super().__init__(parent)
        self.hub, self.check = hub, None
        self.resize(580, 520)
        self.setWindowTitle("Console setup")
        box = QVBoxLayout(self)
        label = QLabel("Experimental guides. Check the output and test each feature in your emulator. "
                       "Review and confirm before editing. Start with a copy.")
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
        if watch:
            from .auto_output import AutoOutput
            self.auto_output = AutoOutput(self, box)
        tools = QHBoxLayout()
        find = QPushButton("Find emulators in folder")
        find.clicked.connect(self.find_apps)
        self.ports = QPushButton("RetroArch player ports")
        self.ports.clicked.connect(self.edit_ports)
        tools.addWidget(find)
        tools.addWidget(self.ports)
        self.mapping = QPushButton("Configure or restore")
        self.mapping.clicked.connect(self.configure)
        tools.addWidget(self.mapping)
        box.addLayout(tools)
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

    def configure(self):
        from .emulator_edits import MappingDialog
        dialog = MappingDialog(self.hub, self.emulator.currentText(), self.player.currentIndex()+1, self)
        dialog.exec()
        dialog.deleteLater()

    def edit_ports(self):
        from .retro_ports import Ports
        dialog = Ports(self)
        dialog.exec()
        dialog.deleteLater()

    def find_apps(self):
        from PySide6.QtWidgets import QFileDialog, QInputDialog
        from joycon2link.setup.discovery import discover
        folder = QFileDialog.getExistingDirectory(self, "Select an emulator folder")
        if not folder:
            return
        try:
            matches, limited = discover(folder)
        except (OSError, ValueError) as exc:
            self.status.setText(str(exc))
            return
        if limited:
            self.status.setText("Search limit reached. Choose a narrower folder.")
        if not matches:
            if not limited:
                self.status.setText("No recognized names within two levels. Try the emulator folder.")
            return
        choices = [(i, app, f"{p.system}  /  {path}") for app, path in matches
                   for i, p in enumerate(PROFILES) if app in p.apps]
        names = [entry[2] for entry in choices]
        choice, ok = QInputDialog.getItem(self, "Possible installations", "Select a setup guide", names, editable=False)
        if ok:
            i, app, _ = choices[names.index(choice)]
            self.system.setCurrentIndex(i)
            self.emulator.setCurrentText(app)

    def select(self):
        self.emulator.blockSignals(True)
        self.emulator.clear()
        self.emulator.addItems(PROFILES[self.system.currentIndex()].apps)
        self.emulator.blockSignals(False)
        if hasattr(self, 'auto_output'):
            self.auto_output.select(self.emulator.currentText())
        self.update_plan()

    def update_plan(self):
        self.stop_check()
        self.status.clear()
        from copy import copy
        cfg = copy(self.hub.cfg)
        cfg.lichii_direct = self.hub.direct is not None
        target = PROFILES[self.system.currentIndex()]
        name = self.emulator.currentText()
        destination = getattr(self.hub.direct, "target", None)
        if name in ("Eden","Eglantine") and destination == name:
            self.body.setPlainText(f"{name} Direct (experimental)\n"
                "Select UCL Direct Dual in the patched emulator for a pair or one full pad. "
                "For separate hands select Left and Right independently. "
                "Check the receiver status while moving a stick. Use Universal for stock builds.")
        else:
            cfg.lichii_direct = destination == "Lichii"
            self.body.setPlainText(plan(target, name, self.player.currentIndex()+1,
                                        cfg, self.hub.snapshot().controllers))
        from joycon2link.setup.emulator_edits import FILES
        self.mapping.setVisible(name in FILES and destination != name)
        self.ports.setVisible(self.emulator.currentText() == "RetroArch")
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
