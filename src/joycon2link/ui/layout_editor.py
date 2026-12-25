"""Device-specific button layout editor. Only Save changes live input."""
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (QDialog, QScrollArea, QWidget, QVBoxLayout, QComboBox, QGridLayout, QLabel,
                               QDialogButtonBox, QMessageBox, QPushButton)
from joycon2link.input.layouts import KEYS, PRESETS, device_key, load_layouts, save_layout


def store():
    return QSettings("JoyCon2Link", "ButtonLayouts-v1")


def attach_layouts(hub):
    hub.pad_layouts = load_layouts(store())


class LayoutEditor(QDialog):
    def __init__(self, hub, address, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Button layout")
        self.hub, self.address = hub, address
        box = QVBoxLayout(self)
        hint = QLabel("Changes apply to this pad across UCL outputs and shortcuts. "
                      "Triggers keep their analog values. Save Original to reset.")
        hint.setWordWrap(True)
        box.addWidget(hint)
        self.presets = QComboBox()
        self.presets.addItems(PRESETS)
        self.presets.setCurrentIndex(-1)
        self.presets.setPlaceholderText("Choose a starting layout")
        self.presets.textActivated.connect(lambda name: self.fill(PRESETS[name]))
        box.addWidget(self.presets)
        from .profiles import names_for
        info = next((r for r in hub.snapshot().controllers if r["address"] == address), {"address": address})
        names = names_for(hub, info)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        controls = QWidget()
        grid = QGridLayout(controls)
        self.fields = {}
        for i, name in enumerate(KEYS):
            col, row = divmod(i, 9)
            field = QComboBox()
            for dest in (*KEYS, "Off"):
                field.addItem(names.get(dest, dest), dest)
            field.setAccessibleName("Output for " + names[name])
            self.fields[name] = field
            label = QLabel()
            label.setTextFormat(Qt.PlainText)
            label.setText(names[name])
            grid.addWidget(label, row, col*2)
            grid.addWidget(field, row, col*2+1)
        scroll.setWidget(controls)
        box.addWidget(scroll, 1)
        available = self.screen().availableGeometry()
        self.resize(min(820, available.width() - 24), min(560, available.height() - 64))
        current = hub.pad_layouts.get(device_key(address))
        self.fill(dict(current.names) if current else {})
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

    def fill(self, mapping):
        for name, field in self.fields.items():
            field.setCurrentIndex(field.findData(mapping.get(name, name)))

    def save(self):
        mapping = {k: v.currentData() for k, v in self.fields.items()}
        try:
            layout = save_layout(store(), self.address, mapping)
        except OSError as e:
            QMessageBox.warning(self, "Layout", str(e))
            return
        self.hub.pad_layouts[device_key(self.address)] = layout
        self.accept()


def add_layout_button(parent, box):
    button = QPushButton("Edit button layout")
    button.clicked.connect(lambda: LayoutEditor(parent.hub, parent.address, parent).exec())
    box.addWidget(button)
