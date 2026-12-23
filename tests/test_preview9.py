import socket
from unittest.mock import Mock
import pytest
from joycon2link.hub import Hub, MotionSample, Model
from joycon2link.config import AppConfig
from joycon2link.protocol.report import Button
from joycon2link.output.lichii_direct import LichiiDirect, TARGETS, _PACKET
from joycon2link.setup.auto_output import Session
from joycon2link.output.direct_live import DirectRouter


def feed(h, address, model=Model.PRO, vendor=0x054c, product=0x09cc, motion=True):
    h.on_hid_sample(address, model=model, kind="ds4" if vendor==0x054c else "pro",
        buttons=int(Button.A | Button.L), left=(.5,.125), right=(-.5,-.25),
        motion=MotionSample(accel_g=(0,-1,0),pitch_dps=90,yaw_dps=0,roll_dps=0) if motion else None,
        battery_mv=None, vendor=vendor, product=product, triggers=(.8,.1))


@pytest.fixture
def receiver(monkeypatch):
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1",0))
        s.settimeout(.3)
        for key in TARGETS:
            monkeypatch.setitem(TARGETS,key,s.getsockname())
        yield s


@pytest.mark.parametrize("target",TARGETS)
@pytest.mark.parametrize("vid,pid",[(0x054c,0x09cc),(0x054c,0x0ce6),(0x057e,0x2009),(0x0e6f,0x0186)])
def test_full_pad_and_disconnect(receiver, target, vid,pid):
    h=Hub(AppConfig())
    feed(h,"pad",vendor=vid,product=pid)
    h.select_direct_source("pad")
    h.set_direct_enabled(True,target=target)
    try:
        feed(h,"other")
        feed(h,"pad",vendor=vid,product=pid)
        left=_PACKET.unpack(receiver.recv(128))
        right=_PACKET.unpack(receiver.recv(128))
        assert left[2:4]==(0,1) and right[2:4]==(1,3)
        assert left[5]==right[5] and left[6]==int(Button.A|Button.L|Button.ZL)
        assert left[7:9]==(.5,-.125) and right[7:9]==(-.5,.25)
        assert right[9:]==(.25,0,0,0,1,0)
        h.detach("pad","test")
        assert [_PACKET.unpack(receiver.recv(128))[3] for _ in range(2)]==[0,0]
    finally:
        h.direct.close()


def test_no_unselected_full_pad_or_wrong_hand(receiver):
    h=Hub(AppConfig(),direct=LichiiDirect("Eden"))
    try:
        feed(h,"pad")
        feed(h,"left",model=Model.LEFT,vendor=0x057e,product=0x2006)
        assert _PACKET.unpack(receiver.recv(128))[2:4] == (0,3)
        with pytest.raises(ValueError):
            h.select_direct_source("left")
        with pytest.raises(ValueError):
            h.select_direct_source("missing")
        h.select_direct_source("pad")
        for _ in range(2):
            assert not _PACKET.unpack(receiver.recv(128))[3]
        feed(h,"left",model=Model.LEFT)
        feed(h,"pad",motion=False)
        assert [_PACKET.unpack(receiver.recv(128))[3] for _ in range(2)]==[1,1]
    finally:
        h.direct.close()


def test_ack_only_from_selected_endpoint(receiver):
    d=LichiiDirect("Eglantine")
    try:
        d.send(1)
        _,address=receiver.recvfrom(128)
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as other:
            other.sendto(b"UCL-OK/1",address)
        receiver.sendto(b"UCL-OK/2",address)
        d.poll(force=True)
        assert d.last_ack is None
        receiver.sendto(b"UCL-OK/1",address)
        d.poll(force=True)
        assert d.last_ack is not None
    finally:
        d.close()


def test_target_switch_restores_original(receiver):
    h=Hub(AppConfig(),direct=LichiiDirect())
    s=Session(h)
    try:
        for name,mode,want in [("Eden","auto",None),("Eden","direct","Eden"),
                               ("Eglantine","direct","Eglantine"),("Lichii","auto","Lichii"),
                               ("Eden","direct","Eden"),("","auto","Lichii")]:
            s.update(name,mode)
            s.update(name,mode)
            assert getattr(h.direct,"target",None)==want
            if want in ("Eden","Eglantine"):
                router=DirectRouter(h,steam_factory=Mock(),focus_factory=Mock())
                router.refresh()
                assert not router.pads_allowed() and router.focus is None
    finally:
        if h.direct:
            h.direct.close()

@pytest.mark.parametrize("model",[Model.PRO,Model.GAMECUBE])
def test_ble_pad_direct_uses_raw_imu_on_one_channel(model, receiver):
    import struct
    h=Hub(AppConfig(gyro_gain=4),direct=LichiiDirect("Eglantine"))
    try:
        h.attach("native",model,interval_ms=7.5,latency=0,supervision_ms=None,dle_tx_octets=None,mtu=None)
        h.select_direct_source("native")
        for _ in range(2):
            assert not _PACKET.unpack(receiver.recv(128))[3]
        data=bytearray(64)
        struct.pack_into("<I",data,4,int(Button.A|Button.ZR))
        struct.pack_into("<6h",data,48,100,200,300,400,500,600)
        h.on_report("native",bytes(data))
        left,right=(_PACKET.unpack(receiver.recv(128)) for _ in range(2))
        assert left[2:4]==(0,1) and right[2:4]==(1,3)
        from joycon2link.protocol.ids import GYRO_DPS_PER_LSB
        assert right[9]==pytest.approx(400*GYRO_DPS_PER_LSB/360)
    finally:
        h.direct.close()

@pytest.mark.parametrize("target", TARGETS)
def test_direct_reconnect_keeps_selected_pad(receiver, target):
    """A second pad must not take over while the selected controller sleeps."""
    hub = Hub(AppConfig())
    feed(hub, "selected")
    feed(hub, "other")
    hub.select_direct_source("selected")
    hub.set_direct_enabled(True, target=target)
    try:
        feed(hub, "selected")
        for side in (0, 1):
            assert _PACKET.unpack(receiver.recv(128))[2] == side
        hub.detach("selected", "sleep")
        for side in (0, 1):
            assert _PACKET.unpack(receiver.recv(128))[2:4] == (side, 0)
        feed(hub, "other", motion=False)
        receiver.settimeout(0.05)
        with pytest.raises(socket.timeout):
            receiver.recv(128)
        receiver.settimeout(0.3)
        feed(hub, "selected")
        assert _PACKET.unpack(receiver.recv(128))[2:4] == (0, 1)
        assert _PACKET.unpack(receiver.recv(128))[2:4] == (1, 3)
    finally:
        hub.direct.close()


@pytest.mark.parametrize("target", ["Eden", "Eglantine"])
def test_receiver_confirmation_expires_and_recovers(receiver, target, monkeypatch):
    hub = Hub(AppConfig(), direct=LichiiDirect(target))
    session = Session(hub)
    try:
        session.update(target, "direct")
        monkeypatch.setattr("time.monotonic", lambda: 100.0)
        hub.direct.last_ack = 99.75
        assert "receiver confirmed" in session.update(target, "direct")[0]
        monkeypatch.setattr("time.monotonic", lambda: 100.75)
        assert "waiting for receiver" in session.update(target, "direct")[0]
        hub.direct.last_ack = 100.75
        assert "receiver confirmed" in session.update(target, "direct")[0]
    finally:
        hub.direct.close()


@pytest.mark.parametrize("target", TARGETS)
def test_direct_switch_releases_both_sides_and_ignores_previous_pad(receiver, target):
    hub = Hub(AppConfig())
    feed(hub, "first")
    feed(hub, "second", motion=False)
    hub.select_direct_source("first")
    hub.set_direct_enabled(True, target=target)

    def read_pair():
        return [_PACKET.unpack(receiver.recv(128))[2:4] for _ in range(2)]

    try:
        feed(hub, "first")
        assert read_pair() == [(0, 1), (1, 3)]
        hub.select_direct_source("second")
        assert read_pair() == [(0, 0), (1, 0)]
        feed(hub, "first")
        feed(hub, "second", motion=False)
        assert read_pair() == [(0, 1), (1, 1)]
        hub.select_direct_source("")
        assert read_pair() == [(0, 0), (1, 0)]
        feed(hub, "second", motion=False)
        feed(hub, "left", model=Model.LEFT, vendor=0x057e, product=0x2006)
        assert _PACKET.unpack(receiver.recv(128))[2:4] == (0, 3)
    finally:
        hub.direct.close()
