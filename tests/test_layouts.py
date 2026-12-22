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


def test_editor_save_cancel_and_reset(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings
    from joycon2link.ui import layout_editor
    app = QApplication.instance() or QApplication([])
    hub = Hub(AppConfig())
    path = str(tmp_path / "layout-editor.ini")
    monkeypatch.setattr(layout_editor, "store", lambda: QSettings(path, QSettings.IniFormat))
    dialog = layout_editor.LayoutEditor(hub, "test")
    dialog.fill({"A":"Y"})
    dialog.reject()
    assert not hub.pad_layouts
    dialog = layout_editor.LayoutEditor(hub, "test")
    dialog.fill({"A":"B", "B":"A"})
    dialog.save()
    restored = Hub(AppConfig())
    layout_editor.attach_layouts(restored)
    assert restored.pad_layouts[device_key("test")].apply(B.A) == B.B
    dialog = layout_editor.LayoutEditor(restored, "test")
    assert dialog.fields["A"].currentText() == "B"
    dialog.fill({})
    dialog.save()
    layout_editor.attach_layouts(restored)
    assert not restored.pad_layouts
    app.processEvents()
