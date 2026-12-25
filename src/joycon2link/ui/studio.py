"""Device Focus. Inspect live input or try a model without generating any input."""
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPalette
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QPushButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from ..config import save_config
from .pad_art import PadCanvas, model_kind
from .summary import battery_text
from .view_model import view_state


MODELS = {
    "DualSense": "dualsense", "DualShock 4": "ds4", "Xbox Series": "xbox",
    "Switch 2 Pro": "pro2", "Switch Pro": "pro", "GameCube": "gamecube",
    "Joy-Con 2  ·  Left": "joycon2-l", "Joy-Con 2  ·  Right": "joycon2-r",
    "Joy-Con  ·  Left": "joycon1-l", "Joy-Con  ·  Right": "joycon1-r",
}


def columns(kind):
    """Names next to the model. Codes refer to positions in the displayed state."""
    directions = [("UP", "Up"), ("LEFT", "Left"), ("RIGHT", "Right"), ("DOWN", "Down")]
    face = [("X", "X"), ("Y", "Y"), ("A", "A"), ("B", "B")]
    left = [("ZL", "ZL"), ("L", "L"), ("MINUS", "Minus"), ("STICK_L", "Left stick")]
    right = [("ZR", "ZR"), ("R", "R"), ("PLUS", "Plus"), ("STICK_R", "Right stick")]
    capture = ("CAPTURE", "Capture")
    if kind in ("ds4", "dualsense"):
        left = [("ZL", "L2"), ("L", "L1"), ("MINUS", "Create" if kind == "dualsense" else "Share"),
                ("STICK_L", "L3")]
        right = [("ZR", "R2"), ("R", "R1"), ("PLUS", "Options"), ("STICK_R", "R3")]
        face = [("X", "Triangle"), ("Y", "Square"), ("B", "Circle"), ("A", "Cross")]
        capture = ("CAPTURE", "Touchpad")
    elif kind == "xbox":
        left = [("ZL", "LT"), ("L", "LB"), ("MINUS", "View"), ("STICK_L", "Left stick")]
        right = [("ZR", "RT"), ("R", "RB"), ("PLUS", "Menu"), ("STICK_R", "Right stick")]
        capture = ("CAPTURE", "Share")
    elif kind == "gamecube":
        return [("L", "L"), ("PLUS", "Start")] + directions, [("R", "R"), ("ZR", "Z")] + face
    if kind.endswith("-l"):
        return left + [capture], directions + [("SL_L", "SL"), ("SR_L", "SR")]
    if kind.endswith("-r"):
        if kind == "joycon2-r":
            right.append(("CHAT", "C"))
        return right + [("HOME", "Home")], face + [("SL_R", "SL"), ("SR_R", "SR")]
    if kind == "pro2":
        right.append(("CHAT", "C"))
    return left + directions + [capture], right + face + [("HOME", "Home")]


def _style(light):
    if light:
        bg, sidebar, border, button = "#f8f7ff", "#f1eeff", "#d0c9ed", "#ebe6ff"
        text, secondary, selection, focus = "#241036", "#594479", "#e1d7ff", "#087ac3"
        highlight, halo = "#603ab5", "#d8d8ff"
    else:
        bg, sidebar, border, button = "#170922", "#201032", "#46315f", "#322046"
        text, secondary, selection, focus = "#faf8ff", "#c8b7ed", "#462476", "#64d2ff"
        highlight, halo = "#6741bc", "#483872"
    return f"""
    QDialog#studio {{ background: {bg}; }}
    QDialog#studio QLabel {{ color: {text}; background: transparent; border: none; padding: 0; }}
    QDialog#studio QLabel#heading {{ font-size: 23px; font-weight: 700; }}
    QDialog#studio QLabel#secondary {{ color: {secondary}; font-size: 14px; }}
    QFrame#rail {{ background: {sidebar}; border: none; border-right: 1px solid {border}; }}
    QListWidget#devices {{ background: {sidebar}; color: {text}; border: none; outline: none;
                          font-size: 14px; font-weight: 600; }}
    QListWidget#devices::item {{ border-radius: 11px; padding: 7px 4px; border: 2px solid transparent; }}
    QListWidget#devices::item:hover {{ background: {button}; }}
    QListWidget#devices::item:selected {{ background: {selection}; border-color: {focus}; color: {text}; }}
    QFrame#stage {{ border: none; border-radius: 14px;
        background: qradialgradient(cx:.5,cy:.55,radius:.55,fx:.5,fy:.55,stop:0 {halo},stop:1 {bg}); }}
    QDialog#studio QPushButton, QDialog#studio QComboBox {{
        background: {button}; color: {text}; border: 1px solid {border};
        padding: 8px 13px; border-radius: 10px; font-size: 14px; font-weight: 600; }}
    QDialog#studio QPushButton#segment {{ padding: 7px 16px; border-radius: 12px; }}
    QDialog#studio QPushButton#action {{ background: {highlight}; color: white; }}
    QDialog#studio QPushButton#input {{ border-radius: 12px; padding: 4px 8px; font-size: 13px; }}
    QDialog#studio QPushButton:checked, QDialog#studio QPushButton#input:checked,
    QDialog#studio QPushButton#segment:checked {{ background: {highlight}; color: white; border-color: {focus}; }}
    QDialog#studio QPushButton:hover, QDialog#studio QPushButton:focus,
    QDialog#studio QComboBox:focus {{ border-color: {focus}; }}
    QDialog#studio QScrollArea, QWidget#bank {{ background: transparent; border: none; }}
    QDialog#studio QScrollBar:vertical {{ background: transparent; border: none; width: 8px; }}
    QDialog#studio QScrollBar::handle:vertical {{
        background: {border}; border-radius: 4px; min-height: 32px; }}
    QDialog#studio QScrollBar::handle:vertical:hover {{ background: {secondary}; }}
    QDialog#studio QScrollBar::add-line:vertical, QDialog#studio QScrollBar::sub-line:vertical {{
        height: 0; border: none; }}
    QDialog#studio QScrollBar::add-page:vertical, QDialog#studio QScrollBar::sub-page:vertical {{
        background: transparent; }}
    """


class Studio(QDialog):
    def __init__(self, hub, parent=None, address=None):
        super().__init__(parent)
        self.hub = hub
        self.setObjectName("studio")
        self.setWindowTitle("UCL  /  Device focus")
        self.setStyleSheet(_style(QApplication.palette().color(QPalette.Window).lightness() > 128))
        self.setMinimumSize(480, 310)
        self.devices = {}
        self.buttons = {}
        self._icons = {}
        self._sources = []
        self._open_mapping = getattr(parent, "open_mapping", None)
        root = QHBoxLayout(self)
        root.setSpacing(0)
        root.setContentsMargins(0, 0, 0, 0)
        self.rail = QFrame()
        self.rail.setObjectName("rail")
        self.rail.setFixedWidth(248)
        sidebar = QVBoxLayout(self.rail)
        sidebar.setContentsMargins(12, 18, 12, 12)
        heading = QLabel("Devices")
        heading.setObjectName("heading")
        sidebar.addWidget(heading)
        self.listing = QListWidget()
        self.listing.setObjectName("devices")
        self.listing.setAccessibleName("Connected devices and previews")
        self.listing.setIconSize(QSize(53, 44))
        self.listing.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.listing.setSpacing(2)
        sidebar.addWidget(self.listing)
        root.addWidget(self.rail)

        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        root.addLayout(self.body, 1)
        top = QHBoxLayout()
        self.heading = QLabel()
        self.heading.setObjectName("heading")
        self.heading.setTextFormat(Qt.PlainText)
        self.heading.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        top.addWidget(self.heading, 1)
        self.source = QComboBox()
        self.source.setAccessibleName("Connected device or sample model")
        self.source.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        top.addWidget(self.source, 1)
        self.mode = QButtonGroup(self)
        for i, label in enumerate(("2D", "3D")):
            button = QPushButton(label)
            button.setAutoDefault(False)
            button.setObjectName("segment")
            button.setCheckable(True)
            button.setAccessibleName(("2D outline", "3D model")[i])
            button.setToolTip(button.accessibleName())
            self.mode.addButton(button, i)
            top.addWidget(button)
        self.mode.button(int(hub.cfg.depth_view)).setChecked(True)
        self.body.addLayout(top)
        self.status = QLabel()
        self.status.setObjectName("secondary")
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.body.addWidget(self.status)

        stage = QFrame()
        stage.setObjectName("stage")
        grid = QHBoxLayout(stage)
        grid.setContentsMargins(0, 0, 0, 0)
        self.canvas = PadCanvas()
        self.canvas.expanded = True
        self.canvas._apply_size()
        self.canvas.setAccessibleName("Controller input display")
        self.banks = []
        self.panels = []
        for i in range(2):
            panel = QScrollArea()
            panel.setWidgetResizable(True)
            panel.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            bank = QWidget()
            bank.setObjectName("bank")
            side = QVBoxLayout(bank)
            side.setSpacing(4)
            side.setContentsMargins(2, 2, 2, 2)
            side.addStretch()
            row = []
            for _ in range(10):
                button = QPushButton()
                button.setObjectName("input")
                button.setCheckable(True)
                button.setAutoDefault(False)
                button.clicked.connect(self.preview)
                side.addWidget(button)
                row.append(button)
            side.addStretch()
            panel.setWidget(bank)
            panel.hide()
            panel.setFixedWidth(max(112, self.fontMetrics().horizontalAdvance("Touchpad") + 52))
            grid.addWidget(panel)
            self.panels.append(panel)
            self.banks.append(row)
            if i == 0:
                grid.addWidget(self.canvas, 1)
        self.body.addWidget(stage, 1)

        self.note = QLabel()
        self.note.setObjectName("secondary")
        self.note.setAlignment(Qt.AlignCenter)
        self.note.setWordWrap(True)
        self.body.addWidget(self.note)
        actions = QHBoxLayout()
        self.test = QPushButton("Test inputs")
        self.test.setObjectName("action")
        self.test.setCheckable(True)
        self.test.toggled.connect(self.toggle_inputs)
        self.mapping = QPushButton("Edit mapping")
        self.mapping.clicked.connect(self.edit_mapping)
        self.reset_button = QPushButton("Reset view")
        self.reset_button.clicked.connect(self.reset)
        self.apply_button = QPushButton("Use on Home")
        self.apply_button.setToolTip("Save the current 2D or 3D display preference for Home")
        self.apply_button.clicked.connect(self.apply)
        close = QPushButton("Done")
        close.clicked.connect(self.reject)
        for button in (self.test, self.mapping, self.reset_button, self.apply_button, close):
            button.setAutoDefault(False)
            actions.addWidget(button)
        self.body.addLayout(actions)
        self.listing.currentRowChanged.connect(self.source.setCurrentIndex)
        self.source.currentIndexChanged.connect(self.select)
        self.mode.idClicked.connect(self.change_mode)
        self.refresh(address)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.frame)
        self.timer.start(20)
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.refresh)
        self.poll.start(600)
        screen = (parent or self).screen().availableGeometry()
        self.resize(min(1120, screen.width() - 32), min(680, screen.height() - 64))

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        narrow = self.width() < 850
        self.rail.setVisible(not narrow)
        self.source.setVisible(narrow)
        self.heading.setVisible(not narrow)
        self.reset_button.setVisible(self.width() >= 700)
        self.apply_button.setVisible(self.width() >= 560)
        self.note.setVisible(self.height() >= 460)
        margin = 12 if narrow or self.height() < 460 else 22
        self.body.setContentsMargins(margin, margin, margin, margin)
        self._update_labels()

    def _icon(self, kind):
        if kind not in self._icons:
            thumbnail = PadCanvas()
            thumbnail.kind = kind
            thumbnail._apply_size()
            thumbnail.setAttribute(Qt.WA_TranslucentBackground)
            image = thumbnail.grab()
            icon = QIcon(image)
            icon.addPixmap(image, QIcon.Selected)
            self._icons[kind] = icon
            thumbnail.deleteLater()
        return self._icons[kind]

    def refresh(self, address=None):
        live = {c["address"]: c for c in self.hub.snapshot().controllers if c.get("connected")}
        self.devices = live
        rows = [(key, c.get("label") or "Controller", model_kind(c)) for key, c in live.items()]
        rows += [(None, name, kind) for name, kind in MODELS.items()]
        if rows == self._sources:
            active = live.get(self.source.currentData())
            if active and (active.get("mode") == "sideways") != self.canvas.sideways:
                self.canvas.set_sample(active)
            self._update_labels()
            return
        old = address or self.source.currentData()
        self._sources = rows
        self.listing.blockSignals(True)
        self.source.blockSignals(True)
        self.listing.clear()
        self.source.clear()
        for key, name, kind in rows:
            prefix = "Connected" if key is not None else "Preview"
            self.source.addItem(f"{prefix}  ·  {name}", key if key is not None else kind)
            item = QListWidgetItem(self._icon(kind), f"{name}\n{prefix}")
            item.setToolTip(item.text())
            self.listing.addItem(item)
        self.source.setCurrentIndex(max(0, self.source.findData(old)))
        self.listing.blockSignals(False)
        self.source.blockSignals(False)
        self.select()

    def _update_labels(self):
        if self.source.currentIndex() < 0:
            return
        key, name, _ = self._sources[self.source.currentIndex()]
        self.heading.setText(self.heading.fontMetrics().elidedText(name, Qt.ElideRight, self.heading.width()))
        self.heading.setToolTip(name)
        if key is None:
            text = "Offline preview  ·  No input sent"
        else:
            device = self.devices[key]
            battery = battery_text(device.get("battery_mv"), device.get("charging_state"))
            text = "Connected" if battery == "-" else f"Connected  ·  Battery {battery}"
        self.status.setText(text)
        self.status.setToolTip(text)

    def select(self):
        index = self.source.currentIndex()
        if index < 0:
            return
        self.listing.setCurrentRow(index)
        key, _, kind = self._sources[index]
        self.live = key is not None
        self.canvas.hub = self.hub if self.live else None
        self.canvas.set_sample(self.devices[key] if self.live else {})
        if not self.live:
            self.canvas.kind = kind
            self.canvas._apply_size()
        self.buttons.clear()
        for bank, items in zip(self.banks, columns(kind)):
            for i, button in enumerate(bank):
                button.setVisible(i < len(items))
                button.setChecked(False)
                button.setAttribute(Qt.WA_TransparentForMouseEvents, self.live)
                button.setFocusPolicy(Qt.NoFocus if self.live else Qt.StrongFocus)
                if i < len(items):
                    code, label = items[i]
                    button.setText(label)
                    self.buttons[code] = button
        self.mapping.setVisible(self.live and callable(self._open_mapping))
        self._update_labels()
        self.reset()
        self.change_mode()

    def toggle_inputs(self, enabled):
        for panel in self.panels:
            panel.setVisible(enabled)
        self.test.setText("Hide inputs" if enabled else "Test inputs")
        self.change_mode()

    def reset(self):
        self.canvas.orbit = (0., 0.)
        self.canvas.reset_attitude()
        if not self.live:
            for button in self.buttons.values():
                button.setChecked(False)
            self.preview()

    def done(self, result):
        self.poll.stop()
        self.timer.stop()
        super().done(result)

    def change_mode(self):
        self.canvas.depth = bool(self.mode.checkedId())
        self.canvas.update()
        hints = []
        if self.test.isChecked():
            hints.append("Press a control to test it." if self.live else "Click a label to highlight a control.")
        if self.canvas.depth:
            hints.append("Drag to rotate. Double-click to reset.")
        self.note.setText("  ".join(hints))
        self.canvas.setToolTip(self.note.text())

    def preview(self):
        if not self.live:
            down = [k for k, b in self.buttons.items() if b.isChecked()]
            self.canvas.state = view_state({"buttons_down": down})
            self.canvas.update()

    def frame(self):
        if self.live and self.isVisible():
            self.canvas.tick()
            if self.test.isChecked():
                for code, button in self.buttons.items():
                    pressed = code in self.canvas.state.pressed
                    if button.isChecked() != pressed:
                        button.setChecked(pressed)

    def edit_mapping(self):
        address = self.source.currentData()
        if not self.live or not callable(self._open_mapping):
            return
        self.accept()
        self._open_mapping(address)

    def apply(self):
        cfg = self.hub.cfg
        cfg.depth_view = self.canvas.depth
        if cfg.config_path is not None:
            save_config(cfg.config_path, cfg)
        self.accept()
