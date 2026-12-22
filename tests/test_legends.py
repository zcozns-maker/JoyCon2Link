from joycon2link.input.legends import legends, held, detect, capabilities
from joycon2link.protocol.report import Button
from joycon2link.input.layouts import compile_layout, device_key
from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.protocol.ids import Model


def test_different_face_maps_and_clicks():
    sony = dict(source="hid", vendor=0x54c, product=0x0ce6)
    labels = legends(sony)
    assert [labels[b] for b in "ABYX"] == ["×","○","□","△"]
    assert labels["MINUS"] == "Create" and labels["STICK_L"] == "L3"
    assert legends(dict(sony, product=0x09cc))["MINUS"] == "Share"
    assert legends(dict(source="ble"))["A"] == "A"
    assert legends(dict(address="sdl:1", vendor=0x057e, product=0x2009))["A"] == "B"
    assert legends({}, "xbox")["ZL"] == "LT"
    assert legends({}, "cube")["ZR"] == "Z"
    assert detect({"source":"hid", "kind":"generic"}) == "generic"
    assert legends({}, custom={"MINUS":"Back"})["MINUS"] == "Back"


def test_physical_survives_mapping():
    hub = Hub(AppConfig())
    hub.pad_layouts[device_key("sony")] = compile_layout({"A":"B"})
    hub.on_hid_sample("sony", model=Model.PRO, kind="ds4", buttons=Button.A, left=(0,1),
                      right=(0,0), motion=None, battery_mv=None, vendor=0x54c, product=0x09cc)
    row = hub.snapshot().controllers[0]
    assert row["buttons"] == Button.B
    assert held(row, legends(row)) == ["×", "L Stick Up"]
    assert capabilities(row)[0] == "HID"
    hub.detach("sony", "lost")
    assert not held(hub.snapshot().controllers[0], legends(row))


def test_profiles_override_is_persistent_and_display_only(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings
    from joycon2link.ui import profiles
    from joycon2link.ui.layout_editor import LayoutEditor
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(profiles, "preferences", lambda: QSettings(str(tmp_path/"prefs.ini"), QSettings.IniFormat))
    hub = Hub(AppConfig())
    hub.on_hid_sample("pad", model=Model.PRO, kind="generic", buttons=Button.A,
                      left=(0,0), right=(0,0), motion=None, battery_mv=None)
    page = profiles.Profiles(hub)
    page.save("ds4", {"A":"Strum"})
    hub.legend_cache.clear()
    page.refresh()
    assert page.live.text() == "Strum"
    dialog = LayoutEditor(hub, "pad")
    assert dialog.fields["A"].currentText() == "Strum"
    assert dialog.fields["A"].currentData() == "A"
    assert not hub.pad_layouts
    page.reset.click()
    assert page.live.text() == "A"
    dialog.close()
    page.close()
    app.processEvents()
