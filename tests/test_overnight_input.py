"""Exercise the optional decoder and the real Devices layout without a radio."""
import os
from pathlib import Path
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QBoxLayout, QPushButton, QComboBox
from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.protocol import native, report
from joycon2link.ui import devices_page


def test_fallback_and_custom_offsets(monkeypatch, tmp_path):
    assert native.load_decoder(Path("relative.dll")) is None
    assert native.load_decoder(tmp_path / "absent.dll") is None
    raw = bytes(range(64))
    monkeypatch.setattr(report, "_NATIVE_DECODE", None)
    standard = report.parse_input_report(raw)
    custom = report.parse_input_report(raw, stick_offset=8, imu_offset=42)
    assert standard != custom
    decoder = Mock(return_value=None)
    monkeypatch.setattr(report, "_NATIVE_DECODE", decoder)
    assert report.parse_input_report(raw) == standard
    assert report.parse_input_report(raw, stick_offset=8, imu_offset=42) == custom
    assert report.parse_input_report(bytearray(raw)) == standard
    decoder.assert_called_once_with(raw)


def test_pairing_controls_stay_inside_page(monkeypatch):
    app = QApplication.instance() or QApplication([])
    shown = []
    original = devices_page.sys
    if original.platform != "win32":
        from types import SimpleNamespace
        monkeypatch.setattr(devices_page, "sys", SimpleNamespace(platform="win32"))
    from PySide6.QtCore import QObject, QEvent

    class Watch(QObject):
        def eventFilter(self, widget, event):
            if (event.type() == QEvent.Show and isinstance(widget, (QComboBox, QPushButton))
                    and widget.isWindow()):
                shown.append(type(widget).__name__)
            return False

    watch = Watch()
    app.installEventFilter(watch)
    try:
        page = devices_page.DevicesPage(Hub(AppConfig()))
        page.resize(400, 700)
        page.show()
        app.processEvents()
        assert not shown
        assert page.pairing_row.direction() == QBoxLayout.TopToBottom
        assert page.actions_row.direction() == QBoxLayout.TopToBottom
        assert all(w.parentWidget() is page for w in (page.scan, page.options, page.pair))
        page.resize(1300, 700)
        app.processEvents()
        assert page.pairing_row.direction() == QBoxLayout.LeftToRight
        assert page.actions_row.direction() == QBoxLayout.LeftToRight
        page.close()
        page.timer.stop()
    finally:
        app.removeEventFilter(watch)
