from unittest.mock import Mock, call

import pytest

from joycon2link.input.grip_usb import GripWatcher
from joycon2link.protocol.rumble import encode_band_packet
from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.protocol.ids import Model
from joycon2link.output.lichii_direct import encode_rumble, parse_rumble


@pytest.mark.parametrize("side", [0, 1])
def test_wire_to_usb_and_expiry(side):
    hub = Hub(AppConfig())
    now = [100.]
    hub.clock = lambda: now[0]
    for model in (Model.LEFT, Model.RIGHT):
        hub.attach("USB-" + model.value, model, interval_ms=None, latency=None,
                   supervision_ms=None, dle_tx_octets=None, mtu=None, source="usb")
    hub.apply_direct_rumble(parse_rumble(encode_rumble(side, 1, 0.5, 160., 1., 320.)))
    addresses = ["USB-left", "USB-right"]
    assert hub.direct_rumble_frame(addresses[1-side]) is None
    hid, done = Mock(), Mock()
    def write(data):
        now[0] += 2
        return len(data)
    hid.device.return_value.write.side_effect = write
    done.wait.side_effect = [False, False, False, True]
    GripWatcher(hub)._rumble_loop(hid, b"path", addresses[side], done)
    assert hid.device.return_value.write.call_args_list == [
        call(encode_band_packet(0, 453, 226).ljust(64, b"\0")),
        call(encode_band_packet(1, 0, 0).ljust(64, b"\0"))]


@pytest.mark.parametrize("addr", ["USB-left", "USB-right"])
@pytest.mark.parametrize("detach", [False, True])
def test_direct_usb_rumble(addr, detach):
    hub, hid, done = Mock(), Mock(), Mock()
    device = hid.device.return_value
    device.write.return_value = 64
    frames = [None] + [(100, 230)] * 17
    if not detach:
        frames += [None, None]
    done.wait.side_effect = [False] * len(frames) + [True]
    hub.direct_rumble_frame.side_effect = frames
    GripWatcher(hub)._rumble_loop(hid, b"path", addr, done)
    assert hub.direct_rumble_frame.call_args_list == [call(addr)] * len(frames)
    device.open_path.assert_called_once_with(b"path")
    expected = [encode_band_packet(i, 100, 230) for i in range(17)]
    expected.append(encode_band_packet(1, 0, 0))
    assert device.write.call_args_list == [call(p.ljust(64, b"\0")) for p in expected]
    device.close.assert_called_once()


def test_usb_write_error_does_not_flood_or_replay():
    hub, hid, done = Mock(), Mock(), Mock()
    hid.device.return_value.write.return_value = -1
    done.wait.side_effect = [False, False, False, True]
    hub.direct_rumble_frame.side_effect = [(100, 230), (23, 4), None]
    GripWatcher(hub)._rumble_loop(hid, b"path", "USB-left", done)
    hid.device.return_value.write.assert_called_once()
    hid.device.return_value.close.assert_called_once()
