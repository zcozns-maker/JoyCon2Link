"""Exercise the actual Desktop shell and dialog handoff, without devices."""
import os
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from joycon2link.config import AppConfig, load_config
from joycon2link.hub import Hub
from joycon2link.ui.gui import MainWindow
from joycon2link.ui.studio import Studio
from joycon2link.ui.theme import apply_theme


def test_dashboard_navigation_and_persistence(monkeypatch, tmp_path):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(QSystemTrayIcon, "show", lambda *_: None)
    path = tmp_path / "controller.toml"
    hub = Hub(AppConfig(config_path=path))
    apply_theme(app, False)
    win = MainWindow(hub, threading.Event())
    win.show()
    try:
        for size in [(1100, 720), (853, 480), (640, 360)]:
            win.resize(*size)
            app.processEvents()
            assert (win.width(), win.height()) == size
            assert win.basic.isVisible() and not win.tools.isVisible()
            win.basic.order.click()
            assert win.basic.players
            win.basic.back.click()
            assert not win.basic.players
            win.basic.settings.click()
            assert win.tools.isVisible()
            win.home_button.click()
            assert win.basic.isVisible()
        win.basic.theme.click()
        assert win.basic.light and load_config(path).light_theme
        assert app.palette().window().color().lightness() > 128
        win.basic.pair.click()
        assert win.devices_page.isVisible() and hub.pair_generation == 0
        win.home_button.click()
        win.basic.help.click()
        assert win.help_page.isVisible()
        win.home_button.click()
        seen = []
        monkeypatch.setattr(Studio, "exec", lambda dialog: seen.append(dialog.test.isChecked()))
        win.basic.devices.click()
        win.basic.inputs_requested.emit()
        assert seen == [False, True] and win._studio is None
        win.basic.theme.click()
        assert not load_config(path).light_theme
    finally:
        win.shutdown()
        apply_theme(app, False)
