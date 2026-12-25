import time
import pytest

from joycon2link.output.lichii_direct import _MULTI
from test_preview9 import AppConfig, Hub, LichiiDirect, feed, receiver


def test_reservation_and_reconnect(receiver):
    d = LichiiDirect("Eglantine")
    hub = Hub(AppConfig(), direct=d)
    try:
        feed(hub, "ds4")
        feed(hub, "pdp", motion=False)
        with pytest.raises(ValueError):
            hub.assign_direct_slot(1, "ds4", d)
        d.send(0)
        _, address = receiver.recvfrom(128)
        receiver.sendto(b"UCL-4P/2", address)
        d.poll(force=True)
        hub.assign_direct_slot(1, "ds4", d)
        hub.assign_direct_slot(2, "pdp", d)
        with pytest.raises(ValueError):
            hub.select_direct_source("ds4")
        with pytest.raises(ValueError):
            hub.assign_direct_slot(3, "ds4", d)
        for name in ("ds4", "pdp"):
            feed(hub, name, motion=name == "ds4")
        frames = [_MULTI.unpack(receiver.recv(128)) for _ in range(4)]
        assert [f[1:5] for f in frames] == [(2,0,1,1),(2,1,3,1),(2,0,1,2),(2,1,1,2)]
        assert [f[-1] for f in frames] == pytest.approx([.8,.1,.8,.1])
        hub.detach("ds4", "test")
        assert [_MULTI.unpack(receiver.recv(128))[3:5] for _ in range(2)] == [(0,1)]*2
        feed(hub, "ds4")
        assert [_MULTI.unpack(receiver.recv(128))[4] for _ in range(2)] == [1,1]
        hub.assign_direct_slot(1, "", d)
        assert d.slots == {"pdp": 2}
        assert [_MULTI.unpack(receiver.recv(128))[3:5] for _ in range(2)] == [(0,1)]*2
        d.multi_until = time.monotonic() - 1
        d.poll(force=True)
        assert receiver.recv(128) == b"UCL-4P/?"
        feed(hub, "pdp")
        receiver.settimeout(.03)
        with pytest.raises(TimeoutError):
            receiver.recv(128)
    finally:
        d.close()


def test_direct_bias_and_feedback(receiver):
    import struct
    from test_rumble_routing import _hub, LEFT, RIGHT
    from joycon2link.output.lichii_direct import _PACKET, encode_rumble
    hub = _hub()
    d = hub.direct = LichiiDirect("Eglantine")
    try:
        sample = bytearray(64)
        struct.pack_into("<h", sample, hub.cfg.imu_offset + 6, 10)
        hub.on_report(LEFT, bytes(sample), host_time=1)
        raw, addr = receiver.recvfrom(128)
        assert _PACKET.unpack(raw)[9] > 0
        rumble = encode_rumble(0, 1, .25, 160, .75, 320)
        receiver.sendto(rumble, addr)
        d.poll(force=True)
        assert not d.take_rumble()
        receiver.sendto(b"UCL-4P/2", addr)
        receiver.sendto(rumble, addr)
        d.poll(force=True)
        gyro = hub.controllers[LEFT].gyro
        gyro.ready = True
        gyro.bias = hub.controllers[LEFT].raw_gyro_dps
        hub.on_report(LEFT, bytes(sample), host_time=1.01)
        assert _PACKET.unpack(receiver.recv(128))[9] == 0
        assert hub.direct_rumble_frame(LEFT)
        assert not hub.direct_rumble_frame(RIGHT)
    finally:
        d.close()
