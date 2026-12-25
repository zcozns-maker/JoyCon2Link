"""Run bounded, hardware-free parity checks with a supplied UCL Desktop library."""
import argparse
import json
from pathlib import Path
import random
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from joycon2link.protocol import native, report, rumble


def exercise(library, seconds, seed):
    decode = native.load_decoder(library)
    encode = native.load_encoder(library)
    if not decode or not encode:
        raise RuntimeError("Missing Desktop codec exports")
    rng = random.Random(seed)
    start = time.monotonic()
    stop = start + seconds
    checkpoint = start
    frames = 0
    baseline = len(report.Button._value2member_map_)
    original = report._NATIVE_DECODE, rumble._NATIVE
    try:
        while time.monotonic() < stop:
            tick = time.monotonic()
            for slot in range(4):
                length = (63, 64, 60, frames % 81)[slot]
                raw = rng.randbytes(length)
                if length < 8:
                    if decode(raw) is not None:
                        raise RuntimeError(f"Short report accepted at frame {frames}")
                    continue
                report._NATIVE_DECODE = None
                expected = report.parse_input_report(raw)
                report._NATIVE_DECODE = decode
                if decode(raw) is None or report.parse_input_report(raw) != expected:
                    raise RuntimeError(f"Input mismatch at frame {frames} slot {slot}")
            high, low = rng.randrange(256), rng.randrange(256)
            pro = bool(frames & 1)
            rumble._NATIVE = None
            packet = rumble.encode_band_packet(frames, high, low, pro=pro)
            if encode(frames, high, low, pro) != packet:
                raise RuntimeError(f"Rumble mismatch at frame {frames}")
            frames += 1
            if tick >= checkpoint:
                if len(report.Button._value2member_map_) != baseline:
                    raise RuntimeError("Permanent button table grew")
                print(json.dumps(dict(seed=seed, elapsed=int(tick-start), frames=frames,
                                      inputs=frames*4, cache=report._button_combination.cache_info().currsize,
                                      status="running")), flush=True)
                checkpoint = tick + 60
            # Avoid trying to catch up after suspend or a busy interval.
            time.sleep(max(0, min(stop, tick+.0075)-time.monotonic()))
    finally:
        report._NATIVE_DECODE, rumble._NATIVE = original
    return dict(seed=seed, elapsed=int(time.monotonic()-start), frames=frames,
                inputs=frames*4, status="passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--seed", type=int, default=1320)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 86400:
        parser.error("Choose 1 to 86400 seconds")
    print(json.dumps(exercise(args.library.resolve(strict=True), args.seconds, args.seed)))
