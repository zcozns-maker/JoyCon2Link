import pytest
from joycon2link.input.layouts import compile_layout, device_key, load_layouts, save_layout
from joycon2link.protocol.report import Button as B
from joycon2link.hub import Hub
from joycon2link.protocol.ids import Model
from joycon2link.config import AppConfig


def test_simultaneous():
    layout = compile_layout({"A":"B", "B":"A", "GL":"A", "PLUS":"Off"})
    assert layout.apply(B.A | B.PLUS | B.ZL) == B.B | B.ZL
    assert layout.apply(B.A | B.B) == B.A | B.B
    assert layout.apply(B.GL | B.B) == B.A
    assert layout.apply(0) == 0
    with pytest.raises(ValueError):
        compile_layout({"A":"ZR"})


def test_layout_persistence(tmp_path):
    from PySide6.QtCore import QSettings
    path = str(tmp_path / "layouts.ini")
    def store():
        return QSettings(path, QSettings.IniFormat)
    save_layout(store(), "pad1", {"A":"X"})
    s = store()
    s.setValue("f"*64, "bad")
    assert load_layouts(store())[device_key("pad1")].apply(B.A) == B.X
    save_layout(store(), "pad1", {})
    assert not load_layouts(store())


def test_per_controller():
    h = Hub(AppConfig())
    h.pad_layouts[device_key("one")] = compile_layout({"A":"Y"})
    for pad in ["one", "two"]:
        h.on_hid_sample(pad, model=Model.PRO, kind="generic", buttons=B.A, left=(0,0),
                        right=(0,0), motion=None, battery_mv=None, triggers=(.3,.4))
    assert h.controllers["one"].last_buttons == B.Y
    assert h.controllers["two"].last_buttons == B.A
    assert h.controllers["one"].last_triggers == (.3,.4)
