from unittest.mock import Mock

from joycon2link.output import lichii_direct as ld


def test_rumble_resync_is_per_hand(monkeypatch):
    sock = Mock()
    monkeypatch.setattr(ld.socket, "socket", lambda *args: sock)
    direct = ld.LichiiDirect()

    def feed(now, *events):
        monkeypatch.setattr(ld.time, "monotonic", lambda: now)
        sock.recvfrom.side_effect = [
            (ld.encode_rumble(side, seq, .6, 160, .6, 320), ld._ENDPOINT)
            for side, seq in events
        ] + [BlockingIOError()]
        direct.poll(force=True)
        return [(c.side, c.sequence) for c in direct.take_rumble()]

    assert feed(1, (0, 65535), (1, 20000)) == [(0, 65535), (1, 20000)]
    assert feed(1.1, (0, 0), (1, 19999), (1, 20000)) == [(0, 0)]
    # A quick relaunch can send low numbers before the old stream expires.
    assert feed(1.9, (0, 1), (1, 1)) == [(0, 1)]
    assert feed(2.1, (0, 0), (1, 2), (1, 2)) == [(1, 2)]
    assert feed(500, (0, 1), (1, 1)) == [(0, 1), (1, 1)]
