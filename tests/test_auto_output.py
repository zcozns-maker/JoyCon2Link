from types import SimpleNamespace
import pytest
from joycon2link.setup.auto_output import Session, detect


class Fake:
    cfg = SimpleNamespace(virtual="xbox360", dsu_enable=True)
    direct = None

    def set_direct_enabled(self, enabled):
        self.direct = object() if enabled else None


def test_process_choices():
    apps = [(1, "LICHII.exe"), (2, "Eden.exe"), (3, "Steam.exe")]
    assert detect(None, None, "Lichii") is None
    assert detect(apps, None, "") is None
    assert detect(apps, "Steam.exe", "Eden") == "Eden"
    assert detect(apps, "Lichii.exe", "Eden") == "Lichii"
    assert detect(apps[1:], None, "Lichii") == "Eden"
    assert detect([(1, "retroarch.cfg"), (2, "FakeEden.exe")], None, "") == ""


@pytest.mark.parametrize("initial", [False, True])
@pytest.mark.parametrize("name", ["Lichii", "Eden", "Eglantine", "Dolphin"])
@pytest.mark.parametrize("rule", ["auto", "universal", "keep"])
def test_session(initial, name, rule):
    h = Fake()
    h.set_direct_enabled(initial)
    s = Session(h)
    s.update(name, rule)
    assert bool(h.direct) == initial
    s.update(name, rule)
    expected = initial if rule == "keep" else rule == "auto" and name == "Lichii"
    assert bool(h.direct) == expected
    s.update("")
    s.update(None)
    s.update("")
    assert bool(h.direct) == expected
    s.update("")
    assert bool(h.direct) == initial and not s.active


def test_switch_and_manual_action():
    h = Fake()
    s = Session(h)
    for name in ("Lichii", "Eden", "Lichii"):
        s.update(name)
        s.update(name)
        assert bool(h.direct) == (name == "Lichii")
    s.update("Lichii", "universal")
    assert not h.direct
    h.set_direct_enabled(True)
    assert s.update("Eden")[1] and h.direct
    s.update("", stop=True)
    assert h.direct


def test_failure_preserves_state():
    h = Fake()
    h.set_direct_enabled = lambda x: "port busy"
    s = Session(h)
    s.update("Lichii")
    assert s.update("Lichii")[0] == "port busy"
    assert not s.active and not h.direct


def test_windows_controls(tmp_path, monkeypatch):
    import sys
    if sys.platform != "win32":
        pytest.skip("Windows only")
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings
    from joycon2link.ui import auto_output as ui
    from joycon2link.ui.console_setup import ConsoleSetup
    from joycon2link.hub import Hub
    from joycon2link.config import AppConfig
    app = QApplication.instance() or QApplication([])
    store = QSettings(str(tmp_path/"auto.ini"), QSettings.IniFormat)
    monkeypatch.setattr(ui, "QSettings", lambda *a: store)
    monkeypatch.setattr(ui, "process_images", lambda: [(42,"Eden.exe")])
    monkeypatch.setattr(ui, "foreground_exe", lambda: "Eden.exe")
    hub = Hub(AppConfig(lichii_direct=True))
    hub.direct = object()
    monkeypatch.setattr(hub, "set_direct_enabled", lambda enabled: setattr(hub, "direct", object() if enabled else None))
    page = ConsoleSetup(hub, "Lichii", watch=True)
    a = page.auto_output
    assert not a.enabled.isChecked()
    a.enabled.click()
    a.policy.setCurrentIndex(1)
    a.poll()
    a.poll()
    assert hub.direct is None and hub.cfg.lichii_direct
    assert "Eden" in a.status.text()
    a.enabled.click()
    assert hub.direct and not a.timer.isActive()
    other = ConsoleSetup(hub, "Lichii", watch=True)
    assert other.auto_output.policy.currentData() == "universal"
    page.close()
    other.close()
    app.processEvents()
