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
