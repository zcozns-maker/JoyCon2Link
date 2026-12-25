"""Exercise the same unsigned 32-bit rollover as Core's UsbDecoder."""
from joycon2link.protocol.report import parse_input_report
from joycon2link.protocol.usb_report import Model, SpecificReport


def test_specific_report_rollover():
    for model, prefix in ((Model.LEFT, 7), (Model.RIGHT, 8)):
        hand = SpecificReport(model)
        hand._total = 0xfffffffe
        for counter, expected in ((254, 0xfffffffe), (255, 0xffffffff),
                                  (0, 0), (0, 0), (3, 3)):
            raw = hand.translate(bytes([prefix, counter]) + bytes(7))
            assert raw is not None
            assert parse_input_report(raw).counter == expected
