"""0.2.6 regressions. All inputs are synthetic."""
import os
import struct
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from joycon2link.input.gyro_aim import GyroAim, AimSettings
from joycon2link.protocol.report import Button
from joycon2link.config import AppConfig, save_config, load_config
from joycon2link.input.hid_watch import HidDevice, HidWatcher
from joycon2link.input.hid_parse import parse_hid
from joycon2link.performance import peer_key, targets
from joycon2link.diag.timing import TimingWindow


def test_two_simultaneous_readers():
    watcher = HidWatcher(AppConfig(), MagicMock())
    first, second = [HidDevice(x, 0x0e6f, 0x0186, x, "test") for x in ("a", "b")]
    sent = []
    class Handle:
        def __init__(self, name):
            self.name = name
        def open_path(self, path):
            pass
        def write(self, payload):
            sent.append(self.name)
    def device(name):
        module = MagicMock()
        module.device.side_effect = [Handle(name), OSError()]
        return module
    opened = set()
    def read(handle):
        if handle.name in opened:
            raise OSError()
        opened.add(handle.name)
        if handle.name == "a":
            watcher._read_loop(second, device("b"), threading.Event())
        return b"\x3f" + bytes(11)
    watcher.read_report = read
    watcher._read_loop(first, device("a"), threading.Event())
    assert sent.count("a") == sent.count("b") > 0
    assert sent == sorted(sent, reverse=True)


@pytest.mark.parametrize("pid", [0x0ce6, 0x0df2])
def test_sony_enhanced(pid):
    usb = bytearray(64)
    usb[0] = 1
    usb[1:5] = bytes([128]*4)
    usb[8] = 0x28
    struct.pack_into("<hhhhhh", usb, 16, 160, 0, 32, 0, 0, 8192)
    bt = bytes([0x31, 0]) + usb[1:] + bytes(13)
    sample = parse_hid(usb, 0x054c, pid)
    assert sample == parse_hid(bt, 0x054c, pid)
    assert sample.gyro_dps == (10, -2, 0)
    assert sample.accel_g == (0, -1, 0)
    assert sample.buttons & Button.A
    assert parse_hid(bt[:49], 0x054c, pid) is None
    out = MagicMock()
    HidWatcher(AppConfig(), MagicMock())._maybe_switch_setup(
        HidDevice("P", 0x054c, pid, "", "PS5"), bt, out)
    out.assert_not_called()


def test_settings_and_independent_fallbacks(tmp_path):
    cfg = AppConfig()
    cfg.speed_profiles[peer_key("2357:0604", "left/P")] = "30"
    cfg.steam_privilege = "keep"
    file = tmp_path / "test.toml"
    save_config(file, cfg)
    loaded = load_config(file)
    assert loaded.steam_privilege == "keep"
    assert targets(loaded, "2357:0604", "LEFT", 7.5) == (30.,)
    assert targets(loaded, "2357:0604", "right", 7.5) == (7.5,11.25,15.)
    assert targets(loaded, "other", "left", 7.5)[0] == 7.5


def test_stall_visible():
    timer = TimingWindow()
    for n in range(60):
        timer.push(n * .0075, n)
    timer.push(.6, 60)
    assert timer.stats().p99_ms > 150


@pytest.mark.parametrize("hz", [100, 250, 500])
def test_aim_and_release(hz):
    sink = MagicMock()
    aim = GyroAim(AimSettings(smoothing_ms=0))
    motion = SimpleNamespace(yaw_dps=-10, pitch_dps=0)
    for i in range(hz+1):
        aim.update(i/hz, motion, Button.ZL, sink)
    assert abs(sum(c.args[0] for c in sink.move.call_args_list)-140) <= 1
    sink.reset_mock()
    aim.update(2, motion, Button.ZL, sink)
    aim.update(2.01, motion, 0, sink)
    for t in (2.02,2.03):
        aim.update(t, motion, Button.ZL | Button.STICK_R, sink)
    sink.move.assert_not_called()
    sink.center.assert_called_once()


def test_tune_ui():
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from joycon2link.ui.tuning import TuningDialog
    from joycon2link.ui.receiver import candidates
    from joycon2link.hub import Hub
    from joycon2link.protocol.ids import Model
    app = QApplication.instance() or QApplication([])
    hub = Hub(AppConfig())
    hub.on_hid_sample("test",model=Model.PRO,kind="pro",buttons=0,left=(0,0),right=(0,0),motion=None,battery_mv=None)
    row = hub.snapshot().controllers[0]
    dialog = TuningDialog(hub,row)
    assert not dialog.speed.isEnabled()
    assert not dialog.aim.isEnabled()
    dialog.close()
    hub.dedicated = True
    hub.adapter_id = "2357:0604"
    hub.controllers["test"].source = "ble"
    dialog = TuningDialog(hub,hub.snapshot().controllers[0])
    dialog.speed.setCurrentIndex(1)
    dialog.save()
    assert hub.cfg.speed_profiles[peer_key(hub.adapter_id,"test")] == "performance"
    assert not list(candidates([dict(usage_page=1,usage=5,path="ROOT#vigem",vendor_id=123,product_id=5)],()))
    assert app



def test_timeout_burst_does_not_change_speed():
    from joycon2link.hub import Hub
    hub = Hub(AppConfig())
    for _ in range(3):
        hub.record_timeout("left")
    assert hub.link_timeouts == {"left": 3}
    assert "11.25" in hub.log[-1]
    assert hub.cfg.interval_ms == 7.5 and not hub.cfg.speed_profiles


def test_stick_mode_and_detach():
    from joycon2link.hub import Hub
    from joycon2link.protocol.ids import Model
    from joycon2link.protocol.motion import MotionSample
    hub = Hub(AppConfig())
    hub.set_aim("pad", AimSettings(target="stick", smoothing_ms=0))
    def report(t, pressed):
        hub.on_hid_sample("pad", model=Model.PRO, kind="pro", buttons=int(pressed),
                          left=(0,0), right=(0,0), battery_mv=None, host_time=t,
                          motion=MotionSample(accel_g=(0,-1,0),pitch_dps=0,yaw_dps=-180,roll_dps=0))
        return next(iter(hub.gamepad_targets()[1].values())).right_stick
    report(1, Button.ZL)
    assert report(1.01, Button.ZL) == (1,0)
    assert report(1.02, 0) == (0,0)
    hub.detach("pad","test")
    assert not hub.aim


def test_device_settings_presets(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings
    from joycon2link.ui import tuning
    from joycon2link.hub import Hub
    from joycon2link.protocol.ids import Model
    from joycon2link.protocol.motion import MotionSample
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(tuning,"QSettings",lambda *_:QSettings(str(tmp_path/"p.ini"),QSettings.IniFormat))
    hub = Hub(AppConfig())
    hub.mouse_sink = MagicMock()
    hub.on_hid_sample("x",model=Model.PRO,kind="pro",buttons=0,left=(0,0),right=(0,0),
                      motion=MotionSample(accel_g=(0,-1,0),pitch_dps=0,yaw_dps=0,roll_dps=0),battery_mv=None)
    dlg=tuning.TuningDialog(hub,hub.snapshot().controllers[0])
    dlg.aim.setChecked(True)
    dlg.profile.setEditText("Example")
    dlg.x.setValue(33)
    dlg.save()
    assert hub.aim["x"].settings.horizontal == 33
    dlg.x.setValue(11)
    dlg.load_preset(0)
    assert dlg.x.value() == 33
    assert app


def test_hid_paths_roundtrip_and_failed_save(tmp_path,monkeypatch):
    cfg = AppConfig()
    cfg.hid_cloak[r"hid#vid_1234\test\pad"] = True
    p = tmp_path / "pad.toml"
    save_config(p,cfg)
    assert load_config(p).hid_cloak == cfg.hid_cloak
    original = p.read_bytes()
    monkeypatch.setattr("joycon2link.config.os.replace", MagicMock(side_effect=PermissionError))
    with pytest.raises(PermissionError):
        save_config(p, AppConfig())
    assert p.read_bytes()==original
    assert list(tmp_path.iterdir())==[p]
