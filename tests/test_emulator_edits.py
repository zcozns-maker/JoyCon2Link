import pytest
from joycon2link.config import AppConfig
from joycon2link.setup.emulator_edits import preview, apply, restore
from joycon2link.setup.lichii import CONTROL_KEYS

DUAL = dict(layout="dual", left="dual", right="dual")
SPLIT = dict(layout="r_p1", left="single", right="sideways")


def switch_config():
    keys = ["enable_udp_controller","udp_input_servers","motion_enabled"]
    for i in (0,1):
        keys.extend(f"player_{i}_{key}" for key in (*CONTROL_KEYS, "type", "connected"))
    lines = ["[Controls]"]
    for k in keys:
        lines += [k+"\\default=true", k+("=" if k=="udp_input_servers" else "=original")]
    lines += ["[Other]", "player_0_button_a=other"]
    return "\r\n".join(lines).encode()


@pytest.mark.parametrize("app", ["Eden", "Eglantine"])
@pytest.mark.parametrize("layout", [DUAL, SPLIT])
@pytest.mark.parametrize("motion_only", [True, False])
def test_dsu(tmp_path, app, layout, motion_only):
    path = tmp_path/"qt-config.ini"
    original = switch_config()
    path.write_bytes(original)
    change = preview(app, path, 1, 0, AppConfig(), layout, motion_only)
    assert b"engine:cemuhookudp" in change.after
    assert (b"player_0_button_a=original" in change.after) == motion_only
    assert (b"player_1_motionleft=original" in change.after) == (layout == DUAL)
    assert change.after.endswith(b"player_0_button_a=other")
    assert path.read_bytes() == original
    backup = apply(change)
    assert backup.read_bytes() == original
    assert preview(app, path, 1, 0, AppConfig(), layout, motion_only).after == change.after
    redo = apply(restore(app, path, backup))
    assert path.read_bytes() == original
    apply(restore(app, path, redo))
    assert path.read_bytes() == change.after


@pytest.mark.parametrize("app,name,content,expected", [
    ("Dolphin", "GCPadNew.ini", "[GCPad1]\r\nDevice = WGInput/1/Pad\r\nButtons/A = B\r\n[GCPad2]\r\nDevice = WGInput/1/Pad", "WGInput/2/Pad"),
    ("Dolphin", "WiimoteNew.ini", "[Wiimote1]\nDevice = SDL/3/Pad", "SDL/2/Pad"),
    ("PCSX2", "PCSX2.ini", "[Pad1]\nCross = SDL-0/A\nStart = SDL-0/Start\n[Pad2]\nCross = SDL-1/A", "SDL-2/A"),
    ("Cemu", "controller0.xml", "<emulated_controller><controller><api>XInput</api><uuid>1</uuid><display_name>Controller 2</display_name></controller></emulated_controller>", "<uuid>2</uuid>"),
])
def test_ports_and_conflicts(tmp_path, app, name, content, expected):
    file = tmp_path / name
    original = content.encode("utf-8-sig")
    file.write_bytes(original)
    change = preview(app,file,1,2,AppConfig(),DUAL)
    assert expected.encode() in change.after and change.after.startswith(b"\xef\xbb\xbf")
    if "[Pad2]" in content:
        assert change.after.endswith(b"Cross = SDL-1/A")
    if "[GCPad2]" in content:
        assert change.after.endswith(b"WGInput/1/Pad")
    file.write_bytes(original+b"more")
    with pytest.raises(ValueError):
        apply(change)
    file.write_bytes(original)
    bak = apply(change)
    file.write_bytes(change.after+b"later")
    with pytest.raises(ValueError):
        restore(app,file,bak)
    file.write_bytes(change.after)
    bak.write_bytes(b"broken")
    with pytest.raises(ValueError):
        restore(app,file,bak)


@pytest.mark.parametrize("app,name,text", [
    ("Dolphin","GCPadNew.ini","[GCPad1]\nDevice = Keyboard"),
    ("Dolphin","GCPadNew.ini","[GCPad1]\nDevice = SDL/1/Pad\nDevice = SDL/2/Pad"),
    ("PCSX2","PCSX2.ini","[Pad1]\nCross = SDL-0/A\nCircle = XInput-1/B"),
    ("Cemu","controller0.xml","<emulated_controller><controller><api>SDL</api></controller></emulated_controller>"),
    ("Cemu","controller1.xml","<emulated_controller/>"),
    ("Eden","qt-config.ini","[Controls]\nunknown=true"),
    ("Eglantine","qt-config.ini","[Other]"),
])
def test_unknown_formats(tmp_path,app,name,text):
    path = tmp_path/name
    path.write_text(text,encoding="utf8")
    with pytest.raises(ValueError):
        preview(app,path,1,2,AppConfig(),DUAL)
    assert len(list(tmp_path.iterdir())) == 1


def test_cancel(tmp_path,monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox
    from joycon2link.hub import Hub
    from joycon2link.ui.emulator_edits import MappingDialog
    app = QApplication.instance() or QApplication([])
    dialog = MappingDialog(Hub(AppConfig()),"Eden",1)
    dialog.path = tmp_path/"qt-config.ini"
    dialog.path.write_bytes(switch_config())
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.No)
    dialog.review()
    assert "Cancelled" in dialog.message.text()
    assert len(list(tmp_path.iterdir())) == 1
    assert dialog.path.read_bytes() == switch_config()
    dialog.close()
    app.processEvents()
