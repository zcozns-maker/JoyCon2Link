import socket
import pytest
from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.setup.console_profiles import PROFILES, plan
from joycon2link.diag.dsu_check import LocalCheck, request, response
from joycon2link.dsu import codec


def test_every_target():
    cfg = AppConfig()
    cfg.lichii_direct = True
    for system in PROFILES:
        for name in system.apps:
            for player in (1, 2):
                text = plan(system, name, player, cfg, [])
                assert system.checks in text and name in text
                assert ("Direct selected" in text) == (name == "Lichii")
                assert ("Manual mode" in text) == (name != "Lichii")
    assert cfg.lichii_direct
    cfg.virtual = "none"
    cfg.dsu_enable = False
    assert "DSU is disabled" in plan(PROFILES[2], "Dolphin", 1, cfg, [])


def test_local_check():
    assert codec.decode_request(request()).msg_type == codec.TYPE_VERSION
    with pytest.raises(ValueError):
        LocalCheck("example.org", 26760)
    with pytest.raises(ValueError):
        response(codec.encode_version(1)[:-1] + b"x")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
        server.bind(("127.0.0.1", 0))
        server.settimeout(1)
        probe = LocalCheck(*server.getsockname())
        try:
            packet, addr = server.recvfrom(256)
            assert packet == request()
            server.sendto(codec.encode_version(10), addr)
            import select
            select.select([probe.sock], [], [], 1)
            assert "responded" in probe.poll()
        finally:
            probe.close()


def test_console_dialog():
    from PySide6.QtWidgets import QApplication
    from joycon2link.ui.console_setup import ConsoleSetup
    app = QApplication.instance() or QApplication([])
    dialog = ConsoleSetup(Hub(AppConfig()), "Eden")
    assert dialog.emulator.currentText() == "Eden"
    dialog.system.setCurrentIndex(2)
    dialog.player.setCurrentIndex(1)
    assert "Dolphin" in dialog.body.toPlainText() and "P2" in dialog.body.toPlainText()
    dialog.close()
    app.processEvents()
