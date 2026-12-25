"""Hardware-free protocol checks. Run explicitly with pytest and Hypothesis."""
import struct

import pytest
from hypothesis import given, settings, strategies as st

from joycon2link.protocol.report import parse_input_report
from joycon2link.protocol.rumble import encode_band_packet


@settings(max_examples=1000, deadline=None)
@given(st.binary(max_size=96))
def test_report_boundaries(data):
    if len(data) < 8:
        with pytest.raises(ValueError):
            parse_input_report(data)
        return
    report = parse_input_report(data)
    counter, buttons = struct.unpack_from("<II", data)
    assert report.counter == counter
    assert int(report.buttons) == buttons & 0x03FFFFFF
    assert (report.left_stick is None) == (len(data) < 16)
    assert (report.right_stick is None) == (len(data) < 16)
    assert (report.gyro is None) == (len(data) < 60)
    if len(data) >= 60:
        assert report.accel + report.gyro == struct.unpack_from("<6h", data, 48)


@settings(max_examples=500, deadline=None)
@given(st.integers(0, 255), st.integers(0, 453), st.integers(0, 453), st.booleans())
def test_rumble_roundtrip(counter, high, low, pro):
    packet = encode_band_packet(counter, high, low, pro=pro)
    assert len(packet) == 17
    assert packet[:2] == bytes((2 if pro else 1, 0x50 | (counter & 15)))
    frame = int.from_bytes(packet[2:7], "little")
    assert (frame >> 10) & 1023 == high
    assert (frame >> 30) & 1023 == low
    assert packet[7:] == bytes(10)
