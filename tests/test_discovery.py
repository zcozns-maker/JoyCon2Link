from joycon2link.setup.discovery import discover, NAMES
from joycon2link.setup.console_profiles import PROFILES


def test_names_and_scope(tmp_path):
    assert set(NAMES) <= {app for p in PROFILES for app in p.apps}
    for f in ["DOLPHIN.EXE", "a/b/retroarch.cfg", "a/b/c/Cemu.exe",
              "roms/Eden.exe", "a/azahar.AppImage", "xemu.exe.bak", ".hidden/lichii"]:
        item = tmp_path/f
        item.parent.mkdir(parents=True, exist_ok=True)
        item.touch()
    matches, limited = discover(tmp_path)
    assert [app for app, _ in matches] == ["Azahar", "Dolphin", "RetroArch"]
    assert not limited and discover(tmp_path, limit=1)[1]


def test_cancel_then_confirm(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication, QMessageBox
    from joycon2link.ui.retro_ports import Ports
    app = QApplication.instance() or QApplication([])
    d = Ports()
    d.path = tmp_path / "retroarch.cfg"
    d.path.write_bytes(b'input_player1_joypad_index="0"')
    d.ports[0].setCurrentIndex(3)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.No)
    d.review(False)
    assert len(list(tmp_path.iterdir())) == 1
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    monkeypatch.setattr(QMessageBox, "information", lambda *a: None)
    d.review(False)
    assert d.path.read_bytes().endswith(b'"2"')
    assert len(list(tmp_path.glob("*.bak"))) == 1
    d.close()
    app.processEvents()
