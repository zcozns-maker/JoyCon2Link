import json
from joycon2link.diag.pad_trial import Trial
from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.protocol.ids import Model


def controller():
    hub = Hub(AppConfig())
    hub.on_hid_sample("private-id", model=Model.PRO, kind="generic", buttons=8, left=(.3,0),
                      right=(0,0), motion=None, battery_mv=None, triggers=(.5,.8))
    return hub


def test_route_and_privacy():
    row = controller().snapshot().controllers[0]
    trial = Trial.begin(row, 10)
    trial.observe([])
    trial.observe([dict(row, source="usb")])
    trial.observe([dict(row, timeouts=3)])
    r = trial.report(25)
    assert r["disconnects"] == r["reconnects"] == 1
    assert r["seconds"] == 15 and r["timeouts"] == 3
    assert r["buttons"] == ["A"] and r["axis_peaks"][0] == .3
    assert "private-id" not in json.dumps(r)
    assert Trial.begin(dict(row, address="sdl:test"), 0).report(3)["rolling_gaps_ms"] is None


def test_stop_retains_comparison():
    from PySide6.QtWidgets import QApplication
    from joycon2link.ui.pad_trial import PadTrial
    app = QApplication.instance() or QApplication([])
    dialog = PadTrial(controller())
    for i in range(3):
        dialog.toggle.click()
        assert dialog.timer.isActive()
        dialog.toggle.click()
        assert not dialog.timer.isActive()
    assert len(dialog.reports()) == 2
    dialog.close()
    app.processEvents()
