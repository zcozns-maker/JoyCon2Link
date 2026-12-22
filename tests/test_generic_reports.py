from joycon2link.input.hid_generic import parse_report_descriptor
from joycon2link.input.hid_parse import parse_hid
from joycon2link.protocol.report import Button


def sample(desc, data):
    return parse_hid(bytes.fromhex(data), 0x0e6f, 0x0186, descriptor=bytes.fromhex(desc))


def test_unsigned_axis_and_signed_non_byte_axis():
    assert sample("05 01 09 30 15 00 25 ff 75 08 95 01 81 02", "ff").left_stick == (1, 0)
    d = "05 01 09 30 16 00 f8 26 ff 07 75 0c 95 01 81 02"
    assert sample(d, "00 08").left_stick == (-1, 0)
    assert sample(d, "00") is None


def test_hat_one_based_and_neutral_release():
    d = "05 01 09 39 15 01 25 08 75 04 95 01 81 42"
    assert sample(d, "01").buttons == Button.UP
    assert sample(d, "00").buttons == 0
    d = "05 09 19 01 29 08 75 01 95 08 81 02"
    assert sample(d, "01").buttons == Button.A
    assert sample(d, "00").buttons == 0


def test_non_switch_descriptor_wins_over_report_id():
    d = "05 01 85 30 09 30 15 00 25 ff 75 08 95 01 81 02"
    assert sample(d, "30 ff" + " 00"*60).left_stick == (1,0)
    assert sample(d, "31 80 80 80 80") is None


def test_interleaved_ids_and_maximum_counts():
    d = "05 01 15 00 25 ff 75 08 95 01 85 01 09 30 81 02 a4 85 02 09 30 81 02 b4 09 31 81 02"
    assert sample(d, "01 ff 00").left_stick == (1,1)
    assert not parse_report_descriptor(bytes.fromhex("05 09 75 01 97 ff ff ff ff 81 02"))


def test_many_signed_and_unsigned_ranges():
    for size in (4, 8, 10, 12, 16):
        for signed in (False, True):
            low = -(1 << (size-1)) if signed else 0
            high = low + (1 << size) - 1
            d = "05 01 09 30 17 " + low.to_bytes(4, "little", signed=True).hex()
            d += " 27 " + high.to_bytes(4, "little").hex() + f" 75 {size:02x} 95 01 81 02"
            for value in (low, low+1, 0, high-1, high):
                raw = (value & ((1 << size)-1)).to_bytes((size+7)//8, "little")
                target = 2 * (value - low) / (high - low) - 1
                assert abs(sample(d, raw.hex()).left_stick[0] - target) < 1e-6
