"""Private, versioned UCL Core codec. No enumeration or device handles."""
import ctypes
from pathlib import Path
import sys
from typing import Callable, Optional

Encoder = Callable[[int, int, int, bool], Optional[bytes]]


def load_encoder(path: Path) -> Optional[Encoder]:
    if not path.is_absolute() or not path.is_file():
        return None
    try:
        fn = ctypes.CDLL(str(path)).ucl_rumble_v1
        fn.argtypes = [ctypes.POINTER(ctypes.c_ubyte), ctypes.c_size_t,
                       ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        fn.restype = ctypes.c_int
    except (OSError, AttributeError):
        return None

    def encode(counter: int, high: int, low: int, pro: bool) -> Optional[bytes]:
        buf = (ctypes.c_ubyte * 17)()
        n = fn(buf, len(buf), counter & 15, high, low, 2 if pro else 1)
        return bytes(buf) if n == len(buf) else None

    return encode


def _library() -> Optional[Path]:
    root = getattr(sys, "_MEIPASS", None)
    if not root or not getattr(sys, "frozen", False):
        return None
    name = "ucl_desktop.dll" if sys.platform == "win32" else "libucl_desktop.so"
    return Path(root) / "native" / name


def bundled_encoder() -> Optional[Encoder]:
    path = _library()
    return load_encoder(path) if path else None


# Precompute the presence mask for each possible partial report length.
_FLAGS = tuple(sum(1 << i for i, n in enumerate((16, 24, 34, 48, 60)) if size >= n)
               for size in range(61))
Decoder = Callable[[bytes], Optional[list[int]]]


def load_decoder(path: Path) -> Optional[Decoder]:
    if not path.is_absolute() or not path.is_file():
        return None
    try:
        fn = ctypes.CDLL(str(path)).ucl_decode_v1
        fn.argtypes = [ctypes.c_char_p, ctypes.c_size_t,
                       ctypes.POINTER(ctypes.c_int64), ctypes.c_size_t]
        fn.restype = ctypes.c_int
    except (OSError, AttributeError):
        return None

    def decode(data: bytes) -> Optional[list[int]]:
        buf = (ctypes.c_int64 * 20)()
        if fn(data, len(data), buf, len(buf)) != len(buf):
            return None
        return buf[:] if buf[0] == _FLAGS[min(60, len(data))] else None

    return decode


def bundled_decoder() -> Optional[Decoder]:
    path = _library()
    return load_decoder(path) if path else None
