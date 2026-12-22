"""Per-controller output preferences, committed only by Settings > Save."""
import sys
from PySide6.QtWidgets import QLabel, QComboBox, QCheckBox
from joycon2link.output.families import TYPES, resolve


class Translation:
    def __init__(self, form, cfg):
        self.rules = {}
        tip = QLabel("Windows virtual pads only. Automatic uses DS4 for Sony and Xbox 360 for other types. "
                     "Native and Direct devices keep their own input. Changes may renumber a pad. "
                     "Close games before saving. Emulator rules are under Emulators.")
        tip.setWordWrap(True)
        form.addRow(tip)
        if cfg.virtual == "none":
            form.addRow(QLabel("Virtual output disabled in the current configuration."))
        for key, label in TYPES.items():
            box = QComboBox()
            default = resolve(key, {}, "xbox360")
            box.addItem("Automatic - " + ("DS4" if default == "ds4" else "Xbox 360"), "auto")
            box.addItem("Xbox 360", "xbox360")
            box.addItem("DualShock 4", "ds4")
            box.addItem("Use previous global setting (" + cfg.virtual + ")", "legacy")
            value = cfg.translations.get(key, "legacy" if cfg.virtual in ("both", "ds4") else "auto")
            box.setCurrentIndex(max(0,box.findData(value)))
            box.setEnabled(sys.platform == "win32" and cfg.virtual != "none")
            form.addRow(label, box)
            self.rules[key] = box
        self.share = QCheckBox("Share physical labels with local emulator plugins")
        self.share.setChecked(cfg.share_labels)
        form.addRow(self.share)
        note = QLabel("Optional. Local apps can request connected controller types, DSU slots, "
                      "custom names and button assignments on UDP 26773. Requires plugin support.")
        note.setWordWrap(True)
        form.addRow(note)

    def save(self, cfg):
        cfg.share_labels = self.share.isChecked()
        cfg.translations = {key:box.currentData() for key,box in self.rules.items() if box.isEnabled()} or cfg.translations

