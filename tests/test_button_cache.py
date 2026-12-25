"""Check flag equivalence and memory bounds on noisy controller traffic."""
from enum import IntFlag
import random

from joycon2link.protocol.report import Button, _button_combination, parse_input_report


def test_button_values_and_display_names():
    reference = IntFlag("Reference", {item.name: item.value for item in Button})
    for code in [0, 1, 8, 9, 0x8000, 0x8001, 0x03FFFFFF, -1, -2, -0x04000000]:
        actual = Button(code)
        expected = reference(code)
        assert actual.value == expected.value
        assert actual.name == expected.name
        assert int(~actual) == int(~expected)
    assert Button.A | Button.B == Button(12)
    assert Button(8) is Button.A


def test_noisy_stream_does_not_intern_each_packet():
    rng = random.Random(1320)
    before = len(Button._value2member_map_)
    for _ in range(10000):
        raw = rng.randbytes(63)
        packet = parse_input_report(raw)
        assert int(packet.buttons) == int.from_bytes(raw[4:8], "little") & 0x03FFFFFF
    assert len(Button._value2member_map_) == before
    assert _button_combination.cache_info().currsize <= 2048
