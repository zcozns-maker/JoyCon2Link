"""Exercise controller handoff without launching Steam or changing drivers."""
from unittest.mock import Mock, call

from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.input import sdl
from joycon2link.input.routes import owner


def test_steam_and_xinput_routes():
    cfg = AppConfig()
    cfg.hid_enable = False
    cfg.sdl_enabled = True
    assert owner(cfg, 0x28de, 0x11ff, "pad") == "blocked"
    assert owner(cfg, 0x28de, 0x1102, "pad") == "sdl"
    assert owner(cfg, 0x045e, 1, "physical&ig_00") == "native"
    assert owner(cfg, 0x045e, 1, "vigem&ig_00") == "blocked"
    assert owner(cfg, 0x045e, 1, "pad", "Steam Virtual Gamepad") == "blocked"


def make_reader(monkeypatch, paths):
    hub = Hub(AppConfig())
    hub.cfg.sdl_enabled = True
    reader = sdl.SDLReader(hub)
    api = reader.api = Mock()
    monkeypatch.setattr(sdl, "ids", lambda _: list(paths))
    api.IsJoystickVirtual.return_value = False
    api.OpenGamepad.side_effect = lambda i: i
    api.GetGamepadSteamHandle.return_value = 0
    api.GetGamepadPathForID.side_effect = paths.get
    api.GetGamepadNameForID.return_value = b"Controller"
    api.GetGamepadVendorForID.return_value = 0x1234
    api.GetGamepadProductForID.return_value = 1
    api.GetGamepadSerial.side_effect = lambda i: str(i).encode()
    api.SetGamepadSensorEnabled.return_value = False
    api.GetGamepadButton.return_value = False
    api.GetGamepadAxis.return_value = 0
    return reader


def test_duplicate_endpoint_and_two_real_pads(monkeypatch):
    paths = {3: b"usb/a", 2: b"usb/b", 1: b"usb/a"}
    reader = make_reader(monkeypatch, paths)
    reader.scan()
    reader.scan()
    assert reader.api.OpenGamepad.call_args_list == [call(1), call(2)]
    del paths[1]
    reader.scan()
    reader.api.CloseGamepad.assert_called_once_with(1)
    assert set(reader.pads) == {2, 3}
    reader.close()


def test_steam_takes_over_then_releases(monkeypatch):
    reader = make_reader(monkeypatch, {1: b"usb/a"})
    reader.pump()
    key = reader.pads[1][1]
    api = reader.api
    api.GetGamepadSteamHandle.return_value = 1 << 42
    api.GetGamepadButton.reset_mock()
    reader.next_scan = float("inf")
    reader.pump()
    api.CloseGamepad.assert_called_once_with(1)
    api.GetGamepadButton.assert_not_called()
    api.RumbleGamepad.assert_not_called()
    api.SetGamepadLED.assert_not_called()
    assert not reader.pads and not reader.hub.controllers[key].connected
    api.GetGamepadSteamHandle.return_value = 0
    reader.next_scan = 0
    reader.pump()
    assert reader.pads[1][1] == key and reader.hub.controllers[key].connected
    reader.close()


def test_steam_takeover_at_rescan_blocks_alias(monkeypatch):
    reader = make_reader(monkeypatch, {1: b"usb/a", 2: b"usb/a", 3: b"usb/b"})
    reader.scan()
    reader.api.GetGamepadSteamHandle.side_effect = lambda i: int(i == 1)
    reader.scan()
    assert set(reader.pads) == {3}
    assert reader.api.OpenGamepad.call_args_list == [call(1), call(3)]
    reader.close()


def test_steam_takes_over_during_feedback(monkeypatch):
    reader = make_reader(monkeypatch, {1: b"usb/a"})
    reader.pump()
    reader.next_scan = float("inf")

    def takeover(key):
        reader.api.GetGamepadSteamHandle.return_value = 1234
        return [("rumble", 123), ("led", 1)]

    reader.hub.drain_feedback = takeover
    reader.api.RumbleGamepad.reset_mock()
    reader.api.SetGamepadLED.reset_mock()
    reader.pump()
    reader.api.RumbleGamepad.assert_not_called()
    reader.api.SetGamepadLED.assert_not_called()
    assert not reader.pads
    reader.close()


def test_ignore_immediately_between_scans(monkeypatch):
    reader = make_reader(monkeypatch, {1: b"usb/a"})
    reader.pump()
    reader.next_scan = float("inf")
    key = reader.pads[1][1]
    reader.hub.cfg.ignored_devices = [key]
    reader.api.GetGamepadButton.reset_mock()
    reader.pump()
    reader.api.GetGamepadButton.assert_not_called()
    assert not reader.pads
    reader.close()


def test_steam_takeover_between_feedback_commands(monkeypatch):
    reader = make_reader(monkeypatch, {1: b"usb/a"})
    reader.pump()
    reader.next_scan = float("inf")
    api = reader.api
    api.RumbleGamepad.reset_mock()
    api.SetGamepadLED.reset_mock()
    api.RumbleGamepad.side_effect = lambda *args: setattr(api.GetGamepadSteamHandle, "return_value", 1234)
    reader.hub.drain_feedback = Mock(return_value=[("rumble", 123), ("led", 1)])
    reader.pump()
    api.RumbleGamepad.assert_called_once()
    api.SetGamepadLED.assert_not_called()
    assert not reader.pads
    reader.close()


def test_ignored_endpoint_cannot_return_under_an_alias(monkeypatch):
    paths = {2: b"usb/a", 3: b"usb/b"}
    reader = make_reader(monkeypatch, paths)
    reader.scan()
    reader.hub.cfg.ignored_devices = [reader.pads[2][1]]
    paths[1] = b"usb/a"
    reader.scan()
    reader.scan()
    assert set(reader.pads) == {3}
    del paths[2]
    reader.scan()
    assert set(reader.pads) == {1, 3}
    reader.close()


def test_steam_takes_over_while_reading_axes(monkeypatch):
    reader = make_reader(monkeypatch, {1: b"usb/a", 2: b"usb/b"})
    reader.pump()
    reader.next_scan = float("inf")
    first, second = (reader.pads[i][1] for i in (1, 2))
    api = reader.api
    reader.hub.on_hid_sample = Mock(wraps=reader.hub.on_hid_sample)

    def read_axis(pad, axis):
        if pad == 1 and axis == 5:
            api.GetGamepadSteamHandle.side_effect = lambda p: (1 << 42) if p == 1 else 0
        return 0

    api.GetGamepadAxis.side_effect = read_axis
    reader.pump()
    assert [c.args[0] for c in reader.hub.on_hid_sample.call_args_list] == [second]
    assert not reader.hub.controllers[first].connected
    assert set(reader.pads) == {2}
    reader.close()


def test_sdl_partial_trigger_travel_survives_digital_threshold():
    from joycon2link.ui.view_model import view_state

    for left, right in ((0, 32767), (11468, 11469), (16384, 23000)):
        bits, _, _, triggers = sdl.decode([False] * len(sdl.KEYS), [0]*4 + [left, right], 0.)
        frame = view_state({"physical_buttons": bits, "triggers": triggers})
        assert (frame.trigger_l, frame.trigger_r) == (left / 32767., right / 32767.)
        assert ("ZL" in frame.pressed) == (left > 11468)
        assert ("ZR" in frame.pressed) == (right > 11468)
    digital = view_state({"physical_buttons": int(sdl.Button.ZL), "triggers": (0., 0.)})
    assert digital.trigger_l == 1. and digital.trigger_r == 0.


def test_steam_owner_survives_lower_id_alias_and_failed_reopen(monkeypatch):
    paths = {2: b"usb/a", 3: b"usb/b"}
    reader = make_reader(monkeypatch, paths)
    reader.pump()
    api = reader.api
    key = reader.pads[2][1]
    reader.next_scan = float("inf")
    api.GetGamepadSteamHandle.side_effect = lambda i: (1 << 42) if i == 2 else 0
    reader.pump()
    paths[1] = paths[2]
    reader.scan()
    assert set(reader.pads) == {3}
    api.OpenGamepad.side_effect = lambda i: None if i == 2 else i
    reader.scan()
    assert set(reader.pads) == {3}
    assert call(1) not in api.OpenGamepad.call_args_list
    api.OpenGamepad.side_effect = lambda i: i
    api.GetGamepadSteamHandle.side_effect = None
    reader.scan()
    assert set(reader.pads) == {2, 3} and reader.pads[2][1] == key
    reader.close()


def test_steam_reservation_ends_on_device_removal(monkeypatch):
    paths = {2: b"usb/a"}
    reader = make_reader(monkeypatch, paths)
    reader.api.GetGamepadSteamHandle.side_effect = lambda i: int(i == 2)
    reader.scan()
    assert not reader.pads
    del paths[2]
    paths[1] = b"usb/a"
    reader.scan()
    assert set(reader.pads) == {1}
    reader.close()


def test_ignore_during_poll_discards_frame_and_reserves_alias(monkeypatch):
    paths = {1: b"usb/a", 2: b"usb/b"}
    reader = make_reader(monkeypatch, paths)
    reader.pump()
    reader.next_scan = float("inf")
    first, second = (reader.pads[i][1] for i in (1, 2))
    reader.hub.on_hid_sample = Mock(wraps=reader.hub.on_hid_sample)

    def ignore(pad, axis):
        if pad == 1 and axis == 5:
            reader.hub.cfg.ignored_devices = [first]
        return 0

    reader.api.GetGamepadAxis.side_effect = ignore
    reader.pump()
    assert [c.args[0] for c in reader.hub.on_hid_sample.call_args_list] == [second]
    paths[3] = paths[1]
    reader.scan()
    assert set(reader.pads) == {2}
    reader.close()


def test_ignore_between_feedback_commands(monkeypatch):
    reader = make_reader(monkeypatch, {1: b"usb/a"})
    reader.pump()
    reader.next_scan = float("inf")
    key = reader.pads[1][1]
    api = reader.api
    api.SetGamepadLED.reset_mock()
    api.RumbleGamepad.side_effect = lambda *args: setattr(reader.hub.cfg, "ignored_devices", [key])
    reader.hub.drain_feedback = Mock(return_value=[("rumble", 123), ("led", 1)])
    reader.pump()
    api.SetGamepadLED.assert_not_called()
    assert not reader.pads
    reader.close()


def test_steam_owns_same_serial_on_a_different_path(monkeypatch):
    paths = {1: b"usb/first", 2: b"usb/second"}
    reader = make_reader(monkeypatch, paths)
    api = reader.api
    api.GetGamepadSerial.side_effect = lambda i: b"shared" if i in (1, 3) else b"other"
    reader.pump()
    first, second = (reader.pads[i][1] for i in (1, 2))
    reader.hub.on_hid_sample = Mock(wraps=reader.hub.on_hid_sample)
    # Steam appears after the first backend has already opened the same pad.
    paths[3] = b"hid/first"
    api.GetGamepadSteamHandle.side_effect = lambda i: (1 << 42) if i == 3 else 0
    reader.next_scan = 0
    reader.pump()
    assert [c.args[0] for c in reader.hub.on_hid_sample.call_args_list] == [second]
    assert not reader.hub.controllers[first].connected
    assert set(reader.pads) == {2}
    # A failed reopen is not evidence that Steam released this controller.
    api.OpenGamepad.side_effect = lambda i: None if i == 3 else i
    reader.scan()
    assert set(reader.pads) == {2}
    del paths[3]
    reader.scan()
    assert reader.pads[1][1] == first and reader.pads[2][1] == second
    reader.close()


def test_failed_enumeration_does_not_release_steam_alias(monkeypatch):
    paths = {2: b"usb/a", 3: b"usb/b"}
    enumerate_ids = sdl.ids
    reader = make_reader(monkeypatch, paths)
    api = reader.api
    api.GetGamepadSteamHandle.side_effect = lambda i: int(i == 2)
    reader.pump()
    second = reader.pads[3]
    api.GetGamepads.return_value = None
    monkeypatch.setattr(sdl, "ids", enumerate_ids)
    reader.scan()
    assert reader.pads.get(3) == second
    paths[1] = paths[2]
    monkeypatch.setattr(sdl, "ids", lambda _: list(paths))
    reader.scan()
    assert set(reader.pads) == {3}
    assert call(1) not in api.OpenGamepad.call_args_list
    reader.close()
