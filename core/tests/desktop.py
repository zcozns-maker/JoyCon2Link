"""Exercise the exact Python to Core boundary used by frozen Desktop."""
import ctypes
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from joycon2link.protocol import rumble
from joycon2link.protocol.native import load_encoder

lib = Path(sys.argv[1]).resolve(strict=True)
native = load_encoder(lib)
if native is None:
    raise RuntimeError("Core bridge missing")
rng = random.Random(2601)
for i in range(4096):
    a, b = rng.randrange(-500, 1000), rng.randrange(-500, 1000)
    pro = bool(i % 2)
    rumble._NATIVE = None
    expected = rumble.encode_band_packet(i, a, b, pro=pro)
    rumble._NATIVE = native
    if native(i, a, b, pro) != expected or rumble.encode_band_packet(i, a, b, pro=pro) != expected:
        raise RuntimeError(f"Codec mismatch at sample {i}")
fn = ctypes.CDLL(str(lib)).ucl_rumble_v1
fn.argtypes = [ctypes.c_void_p, ctypes.c_size_t] + [ctypes.c_int] * 4
guard = ctypes.create_string_buffer(b"x" * 17, 17)
for buf, size, motor in [(None, 17, 1), (guard, 16, 1), (guard, 17, 3)]:
    if fn(buf, size, 0, 0, 0, motor) or guard.raw != b"x" * 17:
        raise RuntimeError("Invalid buffer or motor was accepted")
print("4096 native/desktop packets matched")

from joycon2link.protocol import report
from joycon2link.protocol.native import load_decoder

decoder = load_decoder(lib)
if decoder is None:
    raise RuntimeError("Core decoder missing")
for i in range(8192):
    size = 8 + i % 73
    raw = bytes(rng.randrange(256) for _ in range(size))
    report._NATIVE_DECODE = None
    expected_report = report.parse_input_report(raw)
    report._NATIVE_DECODE = decoder
    if decoder(raw) is None or report.parse_input_report(raw) != expected_report:
        raise RuntimeError(f"Input mismatch at sample {i} length {size}")
decode_fn = ctypes.CDLL(str(lib)).ucl_decode_v1
decode_fn.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
guard_words = (ctypes.c_int64 * 20)(*range(20))
for raw, length, capacity in [(None, 64, 20), (bytes(7), 7, 20), (bytes(64), 64, 19)]:
    if decode_fn(raw, length, guard_words, capacity) or list(guard_words) != list(range(20)):
        raise RuntimeError("Invalid input modified output")
print("8192 native/desktop input reports matched")

from joycon2link.protocol import native as bridge
from joycon2link.input.hid_parse import sony_power

controller = bridge.load_controller(lib)
if controller is None:
    raise RuntimeError("Controller exports missing")
for pid, usb_offset, bt_id, bt_offset in ((0xce6, 53, 49, 54), (0xdf2, 53, 49, 54),
                                         (0x05c4, 30, 17, 32), (0x09cc, 30, 17, 32),
                                         (0x0ba0, 30, 17, 32)):
    for size, code, offset in ((64, 1, usb_offset), (78, bt_id, bt_offset)):
        buf = bytearray(size)
        buf[0] = code
        for status in range(256):
            buf[offset] = status
            if controller.sony(buf, 0x54c, pid) != sony_power(buf, 0x54c, pid):
                raise RuntimeError(f"Battery mismatch {pid} {size} {status}")
bridge.CONTROLLER = controller
if not bridge.ready():
    raise RuntimeError("Desktop startup self-test failed")
print("2560 power reports matched. Core startup passed.")
