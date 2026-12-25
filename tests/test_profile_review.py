import pytest
from joycon2link.config import AppConfig
from joycon2link.setup.emulator_edits import preview, switch_fields
from joycon2link.setup.retro_ports import preview as retro


@pytest.mark.parametrize("app,name,profile,updated", [
    ("Dolphin", "GCPadNew.ini", "[GCPad4]\nDevice = SDL/0/Pad", "SDL/3/Pad"),
    ("PCSX2", "PCSX2.ini", "[Pad4]\nCross = SDL-0/A", "SDL-3/A"),
])
def test_fourth_player(tmp_path, app, name, profile, updated):
    path = tmp_path / name
    path.write_bytes(profile.encode())
    assert updated.encode() in preview(app, path, 4, 3, AppConfig(), {}).after
    assert path.read_bytes() == profile.encode()


def test_cemu_scope(tmp_path):
    path = tmp_path / "controller3.xml"
    label = "<display_name>Controller 1</display_name>"
    body = f"<controller><api>XInput</api><uuid>0</uuid>{label}</controller>"
    xml = f"<emulated_controller>{label}{body}</emulated_controller>"
    path.write_bytes(xml.encode())
    change = preview("Cemu", path, 4, 3, AppConfig(), {})
    assert change.after.count(label.encode()) == 1
    assert b"<uuid>3</uuid>" in change.after
    for bad in [xml.replace(">0<", ">&#48;<"), xml.replace("<api>", "<api>SDL</api><api>")]:
        path.write_bytes(bad.encode())
        with pytest.raises(ValueError):
            preview("Cemu", path, 4, 3, AppConfig(), {})


@pytest.mark.parametrize("servers", ["host:0", "host:65536", "a:1,A:01"])
def test_invalid_servers(servers):
    with pytest.raises(ValueError, match="duplicate or invalid"):
        switch_fields(f"udp_input_servers={servers}", AppConfig(), {}, True)


def test_retro_four(tmp_path):
    path = tmp_path / "retroarch.cfg"
    path.write_bytes(b"".join(f'input_player{i}_joypad_index = "{i}"\n'.encode() for i in range(1, 6)))
    change = retro(path, [0, 1, 2, 3])
    assert len(change.summary) == 4
    assert change.after.endswith(b'player5_joypad_index = "5"\n')
