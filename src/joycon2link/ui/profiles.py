"""Per-device display preferences kept separate from input mappings."""
import json
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtWidgets import (QWidget, QLabel, QVBoxLayout, QHBoxLayout, QComboBox,
                               QPushButton, QMessageBox, QInputDialog)
from joycon2link.input.layouts import device_key
from joycon2link.input.legends import FAMILIES, detect, legends, held, capabilities
from joycon2link.protocol.report import Button


def preferences():
    return QSettings("JoyCon2Link", "PhysicalLabels-v1")


def read(hub, address):
    cache = hub.legend_cache
    if address not in cache:
        try:
            family, overrides = json.loads(preferences().value(device_key(address), '["auto",{}]'))
            if family not in FAMILIES or not isinstance(overrides, dict):
                raise ValueError()
        except (ValueError, TypeError, RecursionError):
            family, overrides = "auto", {}
        cache[address] = family, overrides
    return cache[address]


def names_for(hub, row):
    if not hasattr(hub, "legend_cache"):
        hub.legend_cache = {}
    family, overrides = read(hub, row.get("address", ""))
    return legends(row, family, overrides)


def physical_text(hub, row):
    return "  ·  ".join(held(row, names_for(hub, row)))


class Profiles(QWidget):
    def __init__(self, hub):
        super().__init__()
        self.hub = hub
        hub.legend_cache = {}
        box = QVBoxLayout(self)
        title = QLabel("Physical controls")
        title.setObjectName("title")
        box.addWidget(title)
        hint = QLabel("Press a button to see its physical name before remapping. If the markings differ, "
                      "choose a layout or hold one button and select Rename held button. "
                      "Local plugins can read names if sharing is enabled. Use Edit button layout for output changes.")
        hint.setWordWrap(True)
        box.addWidget(hint)
        self.pick = QComboBox()
        self.family = QComboBox()
        for key, name in FAMILIES.items():
            self.family.addItem(name, key)
        box.addWidget(self.pick)
        box.addWidget(self.family)
        self.details = QLabel()
        self.live = QLabel()
        for label in (self.details, self.live):
            label.setTextFormat(Qt.PlainText)
            label.setWordWrap(True)
            box.addWidget(label)
        self.live.setObjectName("title")
        row = QHBoxLayout()
        self.rename = QPushButton("Rename held button")
        self.reset = QPushButton("Reset names")
        self.edit = QPushButton("Edit button layout")
        for w in (self.rename, self.reset, self.edit):
            row.addWidget(w)
        box.addLayout(row)
        box.addStretch()
        self.rows = {}
        self.pick.currentIndexChanged.connect(self.select)
        self.family.activated.connect(self.change)
        self.reset.clicked.connect(lambda: self.save("auto", {}))
        self.rename.clicked.connect(self.rename_button)
        self.edit.clicked.connect(self.edit_layout)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.refresh()

    def showEvent(self, event):
        self.refresh()
        self.timer.start(75)
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def refresh(self):
        rows = {r["address"]:r for r in self.hub.snapshot().controllers if r["connected"]}
        if list(rows) != list(self.rows):
            old = self.pick.currentData()
            self.pick.blockSignals(True)
            self.pick.clear()
            for key, row in rows.items():
                self.pick.addItem(f"{self.pick.count()+1}. {row['label']}", key)
            self.pick.setCurrentIndex(max(0, self.pick.findData(old)))
            self.pick.blockSignals(False)
            self.rows = rows
            self.select()
        self.rows = rows
        row = rows.get(self.pick.currentData())
        for widget in (self.reset, self.family, self.rename):
            widget.setEnabled(bool(row))
        self.edit.setEnabled(bool(row and row["source"] == "hid"))
        if not row:
            self.details.setText("Wake a controller to see its profile.")
            self.live.clear()
            return
        route, seen = capabilities(row)
        self.details.setText(f"Detected {FAMILIES[detect(row)]}   ·   {route}\n"
                             "Current sample   " + (", ".join(seen) or "No extra data"))
        self.live.setText(physical_text(self.hub, row) or "Press a button or move a stick")

    def select(self):
        address = self.pick.currentData()
        if address:
            self.family.setCurrentIndex(self.family.findData(read(self.hub, address)[0]))

    def save(self, family, custom, address=None):
        address = address or self.pick.currentData()
        if not address:
            return
        settings = preferences()
        key = device_key(address)
        if family == "auto" and not custom:
            settings.remove(key)
        else:
            settings.setValue(key, json.dumps([family, custom]))
        settings.sync()
        if settings.status() != settings.Status.NoError:
            QMessageBox.warning(self, "UCL", "Could not save the physical labels.")
            self.select()
            return
        self.hub.legend_cache[address] = family, custom
        self.select()
        self.refresh()

    def change(self):
        self.save(self.family.currentData(), read(self.hub, self.pick.currentData())[1])

    def rename_button(self):
        self.refresh()
        address = self.pick.currentData()
        row = self.rows.get(address)
        if not row:
            return
        pressed = [b.name for b in Button if row["physical_buttons"] & int(b)]
        if len(pressed) != 1:
            QMessageBox.information(self, "UCL", "Hold exactly one button while clicking Rename.")
            return
        key = pressed[0]
        name, ok = QInputDialog.getText(self, "Physical button", "Printed name or symbol",
                                        text=names_for(self.hub, row)[key])
        if ok:
            family, custom = read(self.hub, address)
            updated = dict(custom)
            if name.strip():
                updated[key] = name.strip()[:32]
            else:
                updated.pop(key, None)
            self.save(family, updated, address)

    def edit_layout(self):
        from .layout_editor import LayoutEditor
        address = self.pick.currentData()
        if address:
            dialog = LayoutEditor(self.hub, address, self)
            dialog.exec()
            dialog.deleteLater()
