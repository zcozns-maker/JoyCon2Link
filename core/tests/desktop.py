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
