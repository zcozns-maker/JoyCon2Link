import math
from joycon2link.config import AppConfig, save_config
from joycon2link.devices import devices, forget, windows_profile
from joycon2link.hub import Hub
from joycon2link.input.sdl import decode, motion_sample, eligible, KEYS
from joycon2link.performance import peer_key
from joycon2link.protocol.ids import Model
from joycon2link.protocol.report import Button

ADDR = "aa:bb:cc:dd:ee:ff"


def test_import_once_and_forget(tmp_path):
    src = tmp_path / "Programs/JoyCon2Link/joycon2link.toml"
    src.parent.mkdir(parents=True)
    cfg = AppConfig()
    cfg.remembered[ADDR] = Model.LEFT.value
    cfg.known_pads["sdl:abc"] = "Test pad"
    cfg.sdl_enabled = True
    save_config(src, cfg)
    before = src.read_bytes()
    args = (tmp_path, tmp_path, tmp_path)
    hub = Hub(windows_profile(*args))
    assert len(devices(hub)) == 2
    forget(hub, ADDR.upper()+"/P", "Bluetooth")
    forget(hub, "sdl:abc", "SDL")
    other = Hub(windows_profile(*args))
    assert other.link_paused(ADDR) and not devices(other)
    assert "sdl:abc" in other.cfg.ignored_devices and other.cfg.sdl_enabled
    assert src.read_bytes() == before
    custom = tmp_path / "custom.toml"
    assert windows_profile(*args, custom).config_path == custom


def test_targeted_pair_is_time_limited():
    hub = Hub(AppConfig())
    hub.cfg.paired_hosts[ADDR] = "11:22:33:44:55:66"
    hub.clock = lambda: 100.
    hub.request_pair()
    assert not hub.pairing_allowed(ADDR)
    hub.request_pair(ADDR)
    assert hub.pairing_allowed(ADDR+"/P")
    assert not hub.pairing_allowed("11:22:33:44:55:66")
    hub.clock = lambda: 191.
    assert not hub.pairing_allowed(ADDR)


def test_temporary_backoff_per_pad():
    h = Hub(AppConfig())
    h.dedicated = True
    h.adapter_id = "2357:0604"
    h.clock = lambda: 100.
    h.attach(ADDR, Model.LEFT, interval_ms=7.5, latency=0, supervision_ms=2000, dle_tx_octets=None, mtu=247)
    for _ in range(3):
        h.record_timeout(ADDR)
    assert h.connection_targets(ADDR, 7.5)[0] > 7.5
    assert h.connection_targets("11:22:33:44:55:66", 7.5)[0] == 7.5
    h.clock = lambda: 701.
    assert h.connection_targets(ADDR, 7.5)[0] == 7.5
    h.cfg.speed_profiles[peer_key(h.adapter_id, ADDR)] = "performance"
    for _ in range(3):
        h.record_timeout(ADDR)
    assert not h.adaptive_rates


def test_sdl_controls_and_exclusions():
    assert not eligible(AppConfig(), 0x045e, 1, "path", "Xbox")
    assert not eligible(AppConfig(), 123, 1, "path", "ViGEm virtual pad")
    bits, left, _, triggers = decode([k == Button.LEFT for k in KEYS],
                                      [0, -32768, 0, 0, 32767, 0], .1)
    assert bits == int(Button.LEFT) | int(Button.ZL)
    assert left == (0., 1.) and triggers == (1., 0.)
    assert motion_sample([0, 0, 0], [math.pi, 0, 0]).pitch_dps == 180.
    assert motion_sample([0, 0, 0], [math.nan, 0, 0]) is None


def test_offline_cards():
    from PySide6.QtWidgets import QApplication, QPushButton
    from joycon2link.ui.devices_page import DevicesPage
    app = QApplication.instance() or QApplication([])
    h = Hub(AppConfig())
    h.cfg.remembered[ADDR] = Model.LEFT.value
    page = DevicesPage(h)
    buttons = {b.text(): b for b in page.findChildren(QPushButton)}
    buttons["Re-pair"].click()
    assert h.pair_target == ADDR
    assert "Reconnect" in buttons and "Forget" in buttons
    page.close()
    page.deleteLater()
    app.processEvents()


def test_sdl_hotplug_and_forget(monkeypatch):
    from unittest.mock import Mock
    from joycon2link.input import sdl
    hub = Hub(AppConfig())
    hub.cfg.sdl_enabled = True
    reader = sdl.SDLReader(hub)
    api = reader.api = Mock()
    monkeypatch.setattr(sdl, "ids", lambda _: [4])
    api.IsJoystickVirtual.return_value = False
    api.GetGamepadSteamHandle.return_value = 0
    api.GetGamepadPathForID.return_value = b"test-path"
    api.GetGamepadNameForID.return_value = b"Test controller"
    api.GetGamepadVendorForID.return_value = 0x1234
    api.GetGamepadProductForID.return_value = 12
    api.GetGamepadSerial.return_value = b"testserial"
    api.SetGamepadSensorEnabled.return_value = False
    api.GetGamepadButton.side_effect = lambda pad, index: index == 0
    api.GetGamepadAxis.return_value = 0
    reader.pump()
    key = next(iter(hub.cfg.known_pads))
    assert hub.controllers[key].connected
    forget(hub, key, "SDL")
    reader.next_scan = 0
    reader.pump()
    assert not reader.pads and not devices(hub)
    reader.close()
