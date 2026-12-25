from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.input.hid_allow import BLUETOOTH_HID_SERVICE
from joycon2link.input.hid_parse import parse_hid
from joycon2link.input.hid_watch import HidDevice, HidWatcher
from joycon2link.input.switch_proto import StickGate
from joycon2link.pad_names import pad_label
from joycon2link.protocol.report import Button


@pytest.mark.parametrize("report_id,count_at", [(1, 33), (17, 35)])
def test_ds4_frame_boundaries(report_id, count_at):
    packet = bytearray(128)
    packet[0] = report_id

    def points():
        return parse_hid(bytes(packet), 0x054c, 0x09cc).touches

    assert points() == ()
    packet[count_at:count_at+10] = bytes.fromhex("01 f0 01 7f e7 3a 80 00 00 00")
    assert points() == ((1.0, 1.0),)
    packet[count_at] = 2
    packet[count_at+10:count_at+19] = bytes.fromhex("00 80 00 00 00 80 00 00 00")
    assert points() == ()
    packet[count_at] = 255
    assert points() == ()


def test_simple_pro_axes_and_buttons():
    idle = bytes.fromhex("3f000008b076bf8250752f7f")
    active = bytes.fromhex("3ff23f01b0760000ffff2f7f")
    gate = StickGate()
    assert gate.simple_sticks(idle) == ((0, 0), (0, 0))
    assert gate.simple_sticks(active) == ((0, 1), (1, 0))
    sample = parse_hid(active, 0, 0)
    assert sample.buttons == (Button.A | Button.L | Button.R | Button.ZL | Button.ZR |
                              Button.MINUS | Button.PLUS | Button.STICK_L | Button.STICK_R |
                              Button.HOME | Button.CAPTURE | Button.UP | Button.RIGHT)
    assert sample.left_stick[1] == 1 and sample.right_stick[0] == 1


def test_two_serialless_controllers_are_distinct():
    cfg = AppConfig()
    watcher = HidWatcher(cfg, Hub(cfg))

    def pads(*paths):
        found = [HidDevice(path, 0x054c, 0x09cc, "", "") for path in paths]
        return {d.path: key for key, d in watcher._present(found).items()}

    pair = pads("one", "two")
    assert pair["one"] != pair["two"]
    assert pads("two", "one") == pair
    assert pads("two")["two"] == pair["two"]
    assert pads("new")["new"] == pair["one"]
    assert pad_label("Wireless Gamepad") == "Wireless Gamepad"
    assert pad_label("Wireless Gamepad", 0, 0, "pro") == "Pro Controller"
    assert pad_label("Wireless Controller", 0x054c, 0x09cc) == "DS4"
    assert pad_label("Wireless Controller", 0x054c, 0x0ce6) == "DualSense"


def test_bluetooth_path_change_replaces_reader():
    cfg = AppConfig()
    watcher = HidWatcher(cfg, Hub(cfg))
    watcher._start_reader = Mock()
    row = dict(path=BLUETOOTH_HID_SERVICE + "new", serial_number="unit")
    hid = SimpleNamespace(enumerate=lambda: [row])
    watcher._supervise(hid)
    watcher._start_reader.assert_not_called()
    row.update(usage_page=1, usage=5)
    ident = "0000:0000:unit"
    watcher._reader_paths[ident] = "old"
    reader = watcher._readers[ident] = Mock()
    watcher.machine.note_online(ident)
    watcher.machine.note_init(ident)
    watcher._supervise(hid)
    reader.join.assert_called_once()
    assert watcher._start_reader.call_args.args[0].path == row["path"]


def test_scan_updates_and_removes_endpoints(monkeypatch):
    from joycon2link.ui import devices_page

    def scan(report, cancel, duration):
        report("one", "Old", 0)
        report("one", "New", 0)
        report("two", "Temporary", 1)
        report("two", "", 1)
        return 1

    monkeypatch.setattr(devices_page.c, "CDLL", lambda path: SimpleNamespace(discover_live=scan))
    changes = []
    rows, _ = devices_page.windows_call(emit=lambda name, key: changes.append((name, key)))
    assert rows == [("New \u2022 Bluetooth", "one")]
    assert changes[-1] == (None, "two")


def test_stream_timeout_releases_handle_after_reopening(monkeypatch):
    from threading import Event
    from joycon2link.input import hid_watch

    cfg = AppConfig()
    watcher = HidWatcher(cfg, Mock())
    pad = HidDevice("test", 0, 0, "unit", "Wireless Gamepad")
    watcher._streaming.add(pad.ident)
    reader = Mock()
    reader.get_report_descriptor.return_value = b''
    reader.read.side_effect = [[], AssertionError("stuck on a silent handle")]
    api = Mock()
    api.device.side_effect = [reader, OSError("shared output")]
    monkeypatch.setattr(hid_watch, "time", SimpleNamespace(monotonic=Mock(side_effect=[0, 6])))
    watcher._read_loop(pad, api, Event())
    reader.read.assert_called_once()
    reader.close.assert_called_once()


def test_remembered_generic_name_updates_once():
    from joycon2link.devices import remember_pad

    cfg = AppConfig()
    hub = Hub(cfg)
    hub.save_config_now = Mock()
    cfg.known_pads["pad"] = "Wireless Gamepad"
    for _ in range(3):
        remember_pad(hub, "pad", "Pro Controller")
    assert cfg.known_pads["pad"] == "Pro Controller"
    hub.save_config_now.assert_called_once()


def test_pro_input_drop_and_wake_through_hub():
    cfg = AppConfig()
    hub = Hub(cfg)
    hub.save_config_now = Mock()
    watcher = HidWatcher(cfg, hub)
    pad = HidDevice(BLUETOOTH_HID_SERVICE, 0, 0, "unit", "Wireless Gamepad")
    idle = bytes.fromhex("3f000008b076bf8250752f7f").ljust(128, bytes(1))
    active = bytes.fromhex("3f020008b076000050752f7f").ljust(128, bytes(1))
    watcher.poll_once([pad], lambda path: idle)
    watcher.poll_once([pad], lambda path: active)
    live = hub.controllers[pad.ident]
    assert live.last_buttons == Button.A
    assert live.last_left[1] > 0.9
    assert hub._friendly(live) == "Pro Controller"
    watcher.poll_once([], lambda path: None)
    assert not live.connected and live.link_state.startswith("reconnecting")
    assert live.last_buttons == 0
    watcher.poll_once([pad], lambda path: idle)
    assert live.connected and live.link_state == "online"
    assert live.last_left == (0, 0)
