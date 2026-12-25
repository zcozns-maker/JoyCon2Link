import hashlib
import json
from pathlib import Path
from unittest.mock import Mock

from joycon2link.controller_db import devices, hardware_id, mappings, parse, references, search


def test_catalog_provenance_and_matching():
    folder = Path("core/catalog")
    source = json.loads((folder / "source.json").read_text(encoding="utf-8"))
    raw = (folder / source["file"]).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == source["sha256"]
    assert (folder / source["license"]).is_file()
    assert len(mappings()) == source["mappings"]
    assert len({r.name for r in mappings()}) == source["distinct_names"]
    ref = source["devices"]
    assert len(references()) == ref["records"]
    assert (folder / ref["license"]).is_file()
    raw = (folder / ref["file"]).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == ref["sha256"]
    assert any("Guitar Hero Live" in row.name for row in devices("12ba:074b"))
    assert any("Steam Controller" in row.name for row in devices("28de:1102"))
    assert not hardware_id("xinput")
    assert not list(parse(["not a mapping", "xinput,,platform:Windows,"]))
    assert any(r.name == "Steam Virtual Gamepad" for r in search("28DE:11FF"))
    assert any("steam" in r.name.casefold() for r in search("steam", "linux"))
    assert len(list(search("045e:028e"))) > 1


def test_catalog_keeps_community_records_separate():
    from PySide6.QtWidgets import QApplication
    from joycon2link.ui.catalog import Catalog
    app = QApplication.instance() or QApplication([])
    page = Catalog(Mock())
    page.filter.setCurrentText("Community mappings")
    assert page.table.topLevelItemCount() == len(mappings())
    page.find.setText("28de:11ff")
    assert page.table.topLevelItemCount() == len(list(search("28de:11ff")))
    assert not page.challenge.isEnabled() and not page.test.isEnabled()
    page.filter.setCurrentText("Hardware index")
    page.find.setText("Flight stick")
    assert page.table.topLevelItemCount() > 0
    assert not page.challenge.isEnabled()
    page.find.clear()
    page.filter.setCurrentText("All")
    assert page.test.isEnabled()
    page.close()
    app.processEvents()


def test_steam_managed_pad_is_never_mirrored(monkeypatch):
    from joycon2link.input import sdl
    from joycon2link.config import AppConfig
    hub = Mock(cfg=AppConfig())
    reader = sdl.SDLReader(hub)
    api = reader.api = Mock()
    monkeypatch.setattr(sdl, "ids", lambda _: [42])
    monkeypatch.setattr(sdl, "eligible", lambda *args: True)
    api.IsJoystickVirtual.return_value = False
    api.GetGamepadPathForID.return_value = b"demo"
    api.GetGamepadNameForID.return_value = b"gamepad"
    api.GetGamepadVendorForID.return_value = 0x1234
    api.GetGamepadProductForID.return_value = 0x4321
    api.GetGamepadSerial.return_value = b"demo-serial"
    api.GetGamepadSteamHandle.return_value = 1 << 42
    reader.scan()
    assert not reader.pads
    api.CloseGamepad.assert_called_once()
    api.SetGamepadSensorEnabled.assert_not_called()
    reader.pads[42] = (12, "pad", 1, 2, "path", "name", False)
    reader.next_scan = float("inf")
    reader.pump()
    assert not reader.pads
    hub.detach.assert_called_once()
    hub.on_hid_sample.assert_not_called()
