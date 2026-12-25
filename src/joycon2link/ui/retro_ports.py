from pathlib import Path
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout, QLabel,
                               QMessageBox, QPushButton, QVBoxLayout)
from joycon2link.setup.retro_ports import preview, commit, restore_preview


class Ports(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("RetroArch player ports")
        self.resize(470, 250)
        box = QVBoxLayout(self)
        hint = QLabel("Close RetroArch first. Choose the device indices shown in RetroArch. "
                      "Only existing player indices will change. Start at Player 1 and fill consecutive ports. "
                      "Each confirmed edit saves a backup beside retroarch.cfg.")
        hint.setWordWrap(True)
        box.addWidget(hint)
        self.path = None
        self.label = QLabel("Choose your active retroarch.cfg")
        self.label.setWordWrap(True)
        box.addWidget(self.label)
        browse = QPushButton("Select retroarch.cfg")
        browse.clicked.connect(self.select_file)
        box.addWidget(browse)
        form = QFormLayout()
        self.ports = []
        for i in range(4):
            combo = QComboBox()
            combo.addItem("Choose index" if i == 0 else "Keep current", None)
            for index in range(16):
                combo.addItem(str(index), index)
            self.ports.append(combo)
            form.addRow(f"Player {i+1}", combo)
        box.addLayout(form)
        apply = QPushButton("Review changes")
        apply.clicked.connect(lambda: self.review(False))
        restore = QPushButton("Review restore from backup")
        restore.clicked.connect(lambda: self.review(True))
        box.addWidget(apply)
        box.addWidget(restore)

    def select_file(self):
        selected, _ = QFileDialog.getOpenFileName(self, "Choose active config", "", "RetroArch (retroarch.cfg)")
        if selected:
            self.path = Path(selected)
            self.label.setText(str(self.path))

    def review(self, restore):
        if not self.path:
            self.select_file()
            if not self.path:
                return
        try:
            if restore:
                file, _ = QFileDialog.getOpenFileName(self, "Choose UCL backup",
                    str(self.path.parent), "UCL backups (*.jc2l-*.bak)")
                if not file:
                    return
                change = restore_preview(self.path, file)
            else:
                ports = [combo.currentData() for combo in self.ports]
                while ports and ports[-1] is None:
                    ports.pop()
                if not ports or None in ports:
                    raise ValueError("Choose consecutive ports starting with Player 1.")
                change = preview(self.path, ports)
            if not change.summary:
                QMessageBox.information(self, "RetroArch", "Already configured.")
                return
            prompt = "\n".join((str(self.path), *change.summary, "Is RetroArch closed and ready for this change?"))
            if QMessageBox.question(self, "Confirm edit", prompt, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) != QMessageBox.Yes:
                return
            backup = commit(change)
            QMessageBox.information(self, "Saved", f"Previous settings backed up to\n{backup}")
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "No change applied", str(exc))
