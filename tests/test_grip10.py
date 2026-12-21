"""Grip Preview 10: Lichii Direct rumble (J2LR) and Direct on/off without a restart."""

import math
import struct
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from joycon2link.config import AppConfig, load_config, save_config
from joycon2link.hub import Hub
from joycon2link.output import lichii_direct as ld
from joycon2link.output.direct_live import DirectRouter
from joycon2link.output.lichii_direct import (
    LichiiDirect, RumbleCommand, encode_rumble, parse_rumble, sequence_newer,
)
from joycon2link.protocol.ids import Model
from joycon2link.protocol.rumble import (
    FULL_AMPLITUDE, HF_FREQ, LF_FREQ, encode_band_packet, unpack_subframe,
)
from joycon2link.ui import restart

LICHII = ("127.0.0.1", 26771)


# ---------------------------------------------------------------- J2LR parsing

def test_rumble_round_trip():
    data = encode_rumble(1, 7, 0.25, 160.0, 0.75, 320.0, ttl_ms=150)
    assert len(data) == 28 and data[:5] == b"J2LR\x01"
    command = parse_rumble(data)
    assert command == RumbleCommand(1, 7, 0.15, 0.25, 160.0, 0.75, 320.0)
    assert not command.silent
    assert parse_rumble(encode_rumble(0, 1, 0.0, 160.0, 0.0, 320.0)).silent


def test_rumble_matches_lichii_wire_layout():
    # Byte offsets as written by JoyCon2LinkWire::EncodeRumble in Lichii.
    data = encode_rumble(0, 0x1234, 0.5, 160.0, 1.0, 320.0, ttl_ms=200)
    assert data[5] == 0 and data[6:8] == b"\x34\x12" and data[8:10] == b"\xc8\x00" and data[10:12] == b"\0\0"
    assert struct.unpack("<4f", data[12:]) == (0.5, 160.0, 1.0, 320.0)


@pytest.mark.parametrize("data", [
    b"",
    b"J2LQ\x01\x01",
    encode_rumble(0, 1, 0.5, 160, 0.5, 320)[:-1],
    encode_rumble(0, 1, 0.5, 160, 0.5, 320) + b"\0",
    b"J2LX" + encode_rumble(0, 1, 0.5, 160, 0.5, 320)[4:],
    b"J2LR\x02" + encode_rumble(0, 1, 0.5, 160, 0.5, 320)[5:],
    encode_rumble(2, 1, 0.5, 160, 0.5, 320),
    encode_rumble(0, 1, math.nan, 160, 0.5, 320),
    encode_rumble(0, 1, 0.5, 160, math.inf, 320),
    encode_rumble(0, 1, 1.5, 160, 0.5, 320),
    encode_rumble(0, 1, -0.5, 160, 0.5, 320),
    encode_rumble(0, 1, 0.5, -1, 0.5, 320),
    encode_rumble(0, 1, 0.5, 160, 0.5, 9000),
])
def test_rumble_rejects_bad_packets(data):
    assert parse_rumble(data) is None


def test_rumble_ttl_is_clamped():
    assert parse_rumble(encode_rumble(0, 1, 0.5, 160, 0.5, 320, ttl_ms=0)).ttl_s == 0.2
    assert parse_rumble(encode_rumble(0, 1, 0.5, 160, 0.5, 320, ttl_ms=1)).ttl_s == 0.02
    assert parse_rumble(encode_rumble(0, 1, 0.5, 160, 0.5, 320, ttl_ms=60000)).ttl_s == 1.0


def test_sequence_wraps():
    assert sequence_newer(5, None)
    assert sequence_newer(6, 5)
    assert not sequence_newer(5, 5)
    assert not sequence_newer(4, 5)
    assert sequence_newer(0, 0xFFFF)
    assert sequence_newer(3, 0xFFFE)
    assert not sequence_newer(0xFFFE, 3)


class FakeSocket:
    def __init__(self):
        self.inbox = []
        self.sent = []
        self.closed = False

    def setblocking(self, _):
        pass

    def recvfrom(self, size):
        if not self.inbox:
            raise BlockingIOError
        data, sender = self.inbox.pop(0)
        return data[:size], sender

    def sendto(self, data, endpoint):
        self.sent.append((data, endpoint))

    def close(self):
        self.closed = True


@pytest.fixture
def sock(monkeypatch):
    fake = FakeSocket()
    monkeypatch.setattr("joycon2link.output.lichii_direct.socket.socket", lambda *_: fake)
    return fake


def test_direct_reads_rumble_and_optical_request_together(sock):
    direct = LichiiDirect()
    sock.inbox += [
        (b"J2LQ\x01\x02", LICHII),
        (encode_rumble(1, 1, 0.1, 160, 0.2, 320), LICHII),
        (encode_rumble(1, 1, 0.9, 160, 0.9, 320), LICHII),        # replayed sequence
        (encode_rumble(0, 4, 0.3, 160, 0.4, 320), ("127.0.0.1", 40000)),  # not Lichii
        (encode_rumble(0, 2, 0.3, 160, 0.4, 320), LICHII),
    ]
    assert direct.requested(1) and not direct.requested(0)
    taken = direct.take_rumble()
    assert [(c.side, c.sequence, c.high_amp) for c in taken] == [(1, 1, pytest.approx(0.2)), (0, 2, pytest.approx(0.4))]
    assert direct.take_rumble() == []


def test_old_style_request_still_works_without_rumble(sock):
    direct = LichiiDirect()
    sock.inbox.append((b"J2LQ\x01\x01", LICHII))
    assert direct.requested(0)


def test_close_marks_hands_disconnected_and_stops_sending(sock):
    direct = LichiiDirect()
    direct.close()
    flags = [struct.unpack("<4sBBBB", data[:8])[3] for data, _ in sock.sent]
    assert flags == [0, 0] and sock.closed
    direct.send(0)
    assert len(sock.sent) == 2


def test_band_packet_sets_each_band():
    packet = encode_band_packet(3, 0x100, 0x40)
    assert packet[0] == 0x01 and packet[1] == 0x53 and len(packet) == 17
    assert unpack_subframe(packet[2:7]) == (HF_FREQ, 0x100, LF_FREQ, 0x40)
    assert unpack_subframe(encode_band_packet(0, 99999, -5)[2:7])[1::2] == (FULL_AMPLITUDE, 0)


# ---------------------------------------------------------------- hub routing and timeout

class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def rig(**cfg):
    hub = Hub(AppConfig(**cfg))
    clock = Clock()
    hub.clock = clock
    for address, model in (("L", Model.LEFT), ("R", Model.RIGHT)):
        hub.attach(address, model, interval_ms=7.5, latency=0, supervision_ms=None,
                   dle_tx_octets=None, mtu=None)
    for address in ("L", "R"):
        hub.drain_feedback(address)
    return hub, clock


def cmd(side, low, high, ttl=0.2, seq=1):
    return RumbleCommand(side, seq, ttl, low, 160.0, high, 320.0)


def test_rumble_goes_to_the_matching_hand_with_both_bands():
    hub, _ = rig()
    hub.apply_direct_rumble(cmd(1, 0.5, 1.0))
    assert hub.drain_feedback("R") == [("rumble", "direct")]
    assert hub.drain_feedback("L") == []
    assert hub.direct_rumble_frame("R") == (FULL_AMPLITUDE, round(0.5 * FULL_AMPLITUDE))
    assert hub.direct_rumble_frame("L") is None


def test_rumble_updates_live_without_queueing_again():
    hub, clock = rig()
    hub.apply_direct_rumble(cmd(0, 0.2, 0.2))
    hub.drain_feedback("L")
    assert hub.direct_rumble_frame("L") is not None
    clock.t += 0.05
    hub.apply_direct_rumble(cmd(0, 0.0, 0.8, seq=2))
    assert hub.drain_feedback("L") == []
    assert hub.direct_rumble_frame("L") == (round(0.8 * FULL_AMPLITUDE), 0)


def test_rumble_stops_when_lichii_goes_quiet():
    hub, clock = rig()
    hub.apply_direct_rumble(cmd(0, 0.6, 0.6, ttl=0.2))
    clock.t += 0.19
    assert hub.direct_rumble_frame("L") is not None
    clock.t += 0.02
    assert hub.direct_rumble_frame("L") is None
    # Nothing left to play; a fresh packet starts a new player.
    hub.drain_feedback("L")
    hub.apply_direct_rumble(cmd(0, 0.6, 0.6, seq=2))
    assert hub.drain_feedback("L") == [("rumble", "direct")]


def test_refresh_keeps_a_long_rumble_alive():
    hub, clock = rig()
    for i in range(20):
        hub.apply_direct_rumble(cmd(1, 0.4, 0.4, ttl=0.2, seq=i + 1))
        clock.t += 0.05
        assert hub.direct_rumble_frame("R") is not None
    assert hub.drain_feedback("R") == [("rumble", "direct")]


def test_explicit_stop_is_immediate():
    hub, _ = rig()
    hub.apply_direct_rumble(cmd(1, 0.4, 0.4))
    hub.apply_direct_rumble(cmd(1, 0.0, 0.0, seq=2))
    assert hub.direct_rumble_frame("R") is None


def test_stalled_player_is_requeued():
    hub, clock = rig()
    hub.apply_direct_rumble(cmd(1, 0.4, 0.4))
    hub.drain_feedback("R")
    clock.t += 0.3  # the player died (failed write) and never asked for a frame
    hub.apply_direct_rumble(cmd(1, 0.4, 0.4, seq=2))
    assert hub.drain_feedback("R") == [("rumble", "direct")]


def test_rumble_respects_the_setting_and_focus():
    hub, _ = rig(direct_rumble=False)
    hub.apply_direct_rumble(cmd(1, 1.0, 1.0))
    assert hub.drain_feedback("R") == [] and hub.direct_rumble_frame("R") is None
    hub, _ = rig()
    hub.focus = SimpleNamespace(direct_live=lambda: False)
    hub.apply_direct_rumble(cmd(1, 1.0, 1.0))
    assert hub.drain_feedback("R") == [] and hub.direct_rumble_frame("R") is None


def test_detach_forgets_rumble():
    hub, _ = rig()
    hub.apply_direct_rumble(cmd(1, 1.0, 1.0))
    hub.detach("R", "test")
    assert hub.direct_rumble_frame("R") is None


def test_on_report_path_polls_direct(sock):
    hub, _ = rig()
    hub.direct = LichiiDirect()
    sock.inbox.append((encode_rumble(0, 9, 0.5, 160, 0.5, 320), LICHII))
    hub._poll_direct()
    assert hub.drain_feedback("L") == [("rumble", "direct")]


def test_direct_rumble_setting_round_trips(tmp_path):
    cfg = AppConfig()
    assert cfg.direct_rumble
    cfg.direct_rumble = False
    path = tmp_path / "j.toml"
    save_config(path, cfg)
    assert load_config(path).direct_rumble is False


# ---------------------------------------------------------------- live enable / disable

def test_direct_turns_on_and_off_live(sock):
    hub, _ = rig()
    woke = []
    hub.on_output = lambda: woke.append(1)
    assert hub.direct is None
    assert "No restart" in hub.set_direct_enabled(True)
    assert isinstance(hub.direct, LichiiDirect) and hub.direct_generation == 1
    assert "already on" in hub.set_direct_enabled(True)
    assert hub.direct_generation == 1
    first = hub.direct
    hub.apply_direct_rumble(cmd(1, 1.0, 1.0))
    assert "off" in hub.set_direct_enabled(False)
    assert hub.direct is None and first.closed and hub.direct_generation == 2
    assert hub.direct_rumble_frame("R") is None
    assert woke == [1, 1]
    assert "on" in hub.set_direct_enabled(True)
    assert hub.direct is not first


def test_direct_socket_failure_leaves_it_off(monkeypatch):
    def boom(*_):
        raise OSError("no sockets")
    monkeypatch.setattr("joycon2link.output.lichii_direct.socket.socket", boom)
    hub, _ = rig()
    assert "Could not start" in hub.set_direct_enabled(True)
    assert hub.direct is None and hub.direct_generation == 0


class FakeSteam:
    def __init__(self):
        self.running = True
        self.stopped = False

    def stop(self):
        self.stopped = True


def router_rig(**cfg):
    hub, _ = rig(**cfg)
    made = {"steam": 0, "focus": 0}

    def steam():
        made["steam"] += 1
        return FakeSteam()

    def focus(steam_running):
        made["focus"] += 1
        return SimpleNamespace(steam=steam_running, direct_live=lambda: True)

    return hub, DirectRouter(hub, steam_factory=steam, focus_factory=focus), made


def test_router_replans_when_direct_turns_on_and_off(sock):
    hub, router, made = router_rig(focus_handoff=True, virtual_with_direct="auto")
    assert router.refresh() and not router.direct_active and router.focus is None
    assert router.pads_allowed()
    assert not router.refresh()
    hub.set_direct_enabled(True)
    assert router.refresh() and router.direct_active
    assert router.focus is not None and hub.focus is router.focus and made == {"steam": 1, "focus": 1}
    assert router.focus.steam() is True
    assert router.pads_allowed()
    hub.set_direct_enabled(False)
    assert router.refresh() and not router.direct_active
    assert router.focus is None and hub.focus is None
    assert router.pads_allowed()
    hub.set_direct_enabled(True)
    assert router.refresh() and made == {"steam": 1, "focus": 2}
    router.close()
    assert hub.focus is None


def test_router_follows_pad_mode_and_handoff_settings(sock):
    hub, router, made = router_rig(focus_handoff=False, virtual_with_direct="off")
    hub.set_direct_enabled(True)
    router.refresh()
    assert router.focus is None and not router.pads_allowed() and made["steam"] == 0
    hub.cfg.virtual_with_direct = "on"
    assert router.refresh() and router.pads_allowed()
    hub.cfg.virtual_with_direct = "auto"
    assert router.refresh() and made["steam"] == 1 and router.pads_allowed()
    router.steam.running = False
    assert not router.pads_allowed()
    hub.cfg.focus_handoff = True
    assert router.refresh() and router.focus is not None


# ---------------------------------------------------------------- restart prompt helpers

def test_relaunch_command_waits_for_this_process():
    command = restart.relaunch_command(["--minimized", "--wait-for-pid", "12", "--skip-setup"],
                                       pid=99, executable="JoyCon2Link.exe", frozen=True)
    assert command == ["JoyCon2Link.exe", "--minimized", "--wait-for-pid", "99"]
    command = restart.relaunch_command([], pid=5, executable="python", frozen=False)
    assert command == ["python", "-m", "joycon2link", "--wait-for-pid", "5"]


def test_wait_flag_is_removed_before_parsing():
    argv = ["--console", "--wait-for-pid", "42", "--config", "x.toml"]
    assert restart.take_wait_flag(argv) == 42
    assert argv == ["--console", "--config", "x.toml"]
    assert restart.take_wait_flag(argv) is None
    assert restart.wait_for_exit(0)

def test_wizard_turns_direct_on_and_off_live(monkeypatch, tmp_path, sock):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from joycon2link.ui.wizard import SetupWizard

    QApplication.instance() or QApplication([])
    monkeypatch.setattr("joycon2link.ble.radio.enumerate_usb", lambda: [])
    hub = Hub(AppConfig(config_path=tmp_path / "w.toml"))
    wizard = SetupWizard(hub)
    wizard.direct.setChecked(True)
    wizard._save(complete=True)
    assert hub.direct is not None and load_config(tmp_path / "w.toml").lichii_direct
    assert "No restart" in hub.banner and getattr(wizard, "restart_prompt", None) is None
    wizard.direct.setChecked(False)
    wizard._save(complete=True)
    assert hub.direct is None and "No restart" in hub.banner
    wizard.deleteLater()
