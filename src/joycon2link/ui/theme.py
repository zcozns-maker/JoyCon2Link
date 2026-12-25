"""Shared UCL colors for Qt widgets, native menus and rendered controllers."""
from pathlib import Path

from PySide6.QtGui import QColor, QPalette


_COLORS = {
    "window": ("#160d27", "#f7f6ff"),
    "text": ("#f5f2ff", "#241343"),
    "dim": ("#c5bbdf", "#51456e"),
    "disabled": ("#aaa2c0", "#74698a"),
    "panel": ("#221535", "#eeeaff"),
    "line": ("#493566", "#c1b7df"),
    "inset": ("#110b1f", "#ffffff"),
    "active": ("#392360", "#dfd8ff"),
    "button": ("#302046", "#e5e0fb"),
    "hover": ("#462b73", "#d4c8ff"),
    "accent": ("#74d9ff", "#006eb3"),
    "edge": ("#c8c1ff", "#625395"),
    "warn": ("#ffd083", "#864006"),
    "bad": ("#ff9fae", "#b21e43"),
}

_TEMPLATE = """
QWidget {
    background: @window@;
    color: @text@;
    font-family: "Segoe UI", "Helvetica Neue", sans-serif;
    font-size: 14px;
}
QLabel, QCheckBox, QRadioButton { background: transparent; }
QMainWindow { background: @window@; }
QScrollArea { border: none; background: @window@; }
QScrollArea > QWidget > QWidget { background: @window@; }
QTabWidget::pane { border: none; }
QTabBar::tab { color: @dim@; background: @panel@; padding: 9px 12px;
              border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 3px; }
QTabBar::tab:selected { background: @active@; color: @accent@; border-bottom: 2px solid @accent@; }
QTabBar::tab:disabled { color: @disabled@; }
QFrame#card {
    background: @panel@;
    border: 1px solid @line@;
    border-radius: 14px;
}
QFrame#banner {
    background: @active@;
    border: 1px solid @accent@;
    border-radius: 10px;
}
QLabel#title { font-size: 22px; font-weight: 650; letter-spacing: 0.2px; }
QLabel#subtle { color: @dim@; }
QLabel#live { color: @accent@; font-family: "Cascadia Mono", Consolas, monospace; }
QLabel#warn { color: @warn@; font-family: "Cascadia Mono", Consolas, monospace; }
QLabel#bad { color: @bad@; font-family: "Cascadia Mono", Consolas, monospace; }
QLabel#mutedmono { color: @dim@; font-family: "Cascadia Mono", Consolas, monospace; }
QLabel#pill {
    background: @button@;
    border-radius: 9px;
    padding: 4px 10px;
    color: @dim@;
}
QPushButton {
    background: @button@;
    border: 1px solid @line@;
    border-radius: 8px;
    padding: 7px 14px;
}
QPushButton:hover { background: @hover@; }
QPushButton:checked { background: @active@; border-color: @accent@; }
QPushButton#primary { background: #7041cf; border: 1px solid #977bff; color: white; font-weight: 650; }
QPushButton#primary:hover { background: #6034bb; }
QFrame#pairCard { background: @panel@; border: 1px solid @line@; border-radius: 14px; }
QLabel#batteryStatus { color: @accent@; padding: 4px 8px; background: @button@; border-radius: 7px; }
QRadioButton#connectionOption { padding: 12px; border: 1px solid @line@; border-radius: 10px; }
QRadioButton#connectionOption:checked { background: @active@; border: 1px solid @accent@; }
QPlainTextEdit, QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background: @inset@;
    border: 1px solid @line@;
    border-radius: 8px;
    padding: 4px 8px;
    selection-background-color: #6744b5; selection-color: white;
}
QComboBox { padding-right: 30px; }
QComboBox::drop-down { width: 26px; border: none; }
QComboBox::down-arrow { image: url("@down@"); width: 14px; height: 10px; }
QSlider::groove:horizontal { height: 4px; background: @line@; border-radius: 2px; }
QSlider::handle:horizontal {
    width: 16px; height: 16px; margin: -6px 0; background: @accent@; border-radius: 8px;
}
QCheckBox { spacing: 8px; padding: 2px 0; }
QRadioButton { spacing: 10px; }
QCheckBox::indicator, QRadioButton::indicator, QMenu::indicator:non-exclusive, QMenu::indicator:exclusive {
    width: 16px; height: 16px; border: 2px solid @edge@; border-radius: 3px; background: @inset@;
}
QCheckBox::indicator:hover, QRadioButton::indicator:hover,
QCheckBox::indicator:focus, QRadioButton::indicator:focus { border-color: @accent@; }
QCheckBox::indicator:checked, QRadioButton::indicator:checked, QMenu::indicator:checked {
    background: #a7adff; border-color: @edge@; image: url("@tick@");
}
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled { border-color: @disabled@; }
QCheckBox::indicator:disabled:checked, QRadioButton::indicator:disabled:checked { background: @disabled@; }
QCheckBox:disabled, QRadioButton:disabled { color: @disabled@; }
QPushButton:focus, QComboBox:focus, QLineEdit:focus { border-color: @accent@; }
QDialog { background: @window@; }
""".replace("@down@", Path(__file__).with_name("down.svg").resolve().as_posix()).replace("@tick@", Path(__file__).with_name("tick.svg").resolve().as_posix())


def stylesheet(light):
    result = _TEMPLATE
    for name, shades in _COLORS.items():
        result = result.replace(f"@{name}@", shades[int(light)])
    return result


STYLESHEET = stylesheet(False)


def apply_theme(app, light):
    palette = app.palette()
    for role, name in (
        (QPalette.Window, "window"), (QPalette.WindowText, "text"),
        (QPalette.Base, "inset"), (QPalette.AlternateBase, "panel"),
        (QPalette.Button, "button"), (QPalette.ButtonText, "text"),
        (QPalette.Text, "text"), (QPalette.Link, "accent"),
        (QPalette.ToolTipBase, "panel"), (QPalette.ToolTipText, "text"),
        (QPalette.PlaceholderText, "dim"),
    ):
        palette.setColor(role, QColor(_COLORS[name][int(light)]))
    palette.setColor(QPalette.Highlight, QColor("#6744b5"))
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet(light))
