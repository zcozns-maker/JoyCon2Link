"""Find candidate digital controls from labelled gamepad input reports, offline only.

Input JSON is an object mapping 'idle' and each held button name to lists of
hexadecimal packets. Collect at least three samples per state, exercising one
control at a time. Separate each device, transport, mode and report ID.
No device writes, identifier collection or runtime profile changes.
"""
import argparse
import json
from pathlib import Path
import re


def candidates(groups):
    if not isinstance(groups, dict) or "idle" not in groups or not 2 <= len(groups) <= 100:
        raise ValueError("Include idle and at least one button")
    states = {}
    width = None
    for label, samples in groups.items():
        if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9 _+-]{1,40}", label):
            raise ValueError("Use short button labels")
        if not isinstance(samples, list) or not 3 <= len(samples) <= 4096:
            raise ValueError("Expected at least three reports per state")
        for sample in samples:
            if not isinstance(sample, str) or len(sample) > 4096:
                raise ValueError("Use hex reports")
            data = bytes.fromhex(sample)
            if width is None:
                width = len(data)
            if len(data) != width or not 1 <= width <= 1024:
                raise ValueError("Use a single report size")
            bits = int.from_bytes(data, "little")
            ones, any_set = states.get(label, (bits, 0))
            states[label] = ones & bits, any_set | bits
    # Ignore counters and sensor bits that move within any state.
    noisy = 0
    for ones, any_set in states.values():
        noisy |= ones ^ any_set
    idle = states.pop("idle")[0]
    differences = {name: (ones ^ idle) & ~noisy for name, (ones, _) in states.items()}
    shared = seen = 0
    for mask in differences.values():
        shared |= seen & mask
        seen |= mask
    result = {}
    for name, mask in differences.items():
        unique = mask & ~shared
        matches = []
        while unique:
            bit = unique & -unique
            offset, shift = divmod(bit.bit_length() - 1, 8)
            matches.append(dict(byte=offset, mask=f"0x{1 << shift:02x}", active_low=bool(idle & bit)))
            unique ^= bit
        result[name] = matches
    return dict(report_bytes=width, unstable_bits=noisy.bit_count(), shared_bits=shared.bit_count(),
                candidates=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        if args.file.stat().st_size > 4_194_304:
            raise ValueError("Split captures into files of at most 4 MiB")
        result = candidates(json.loads(args.file.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
