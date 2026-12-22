from joycon2link.config import AppConfig
from joycon2link.input.routes import owner


def test_single_owner():
    cfg = AppConfig()
    cfg.hid_enable = True
    cfg.sdl_enabled = True
    assert owner(cfg, 0x057e, 0x2067, "physical") == "grip"
    assert owner(cfg, 0x045e, 0x028e, "physical") == "native"
    assert owner(cfg, 0x054c, 0x0ce6, "physical") == "hid"
    assert owner(cfg, 0x054c, 0x0ce6, "ViGEm") == "blocked"
    assert owner(cfg, 0x1234, 1, "physical", "UCL Gamepad") == "blocked"
    assert owner(cfg, 0x1234, 1, "physical") == "sdl"
    cfg.hid_allow = ((0x1234, 1),)
    assert owner(cfg, 0x1234, 1, "physical") == "hid"
    cfg.hid_enable = False
    assert owner(cfg, 0x1234, 1, "physical") == "sdl"
    cfg.sdl_enabled = False
    assert owner(cfg, 0x1234, 1, "physical") == "native"
