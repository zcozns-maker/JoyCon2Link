"""Validate unambiguous digital candidates against a separate labelled replay."""
import argparse
import json
from pathlib import Path


def replay(profile, frames):
    width = profile["report_bytes"]
    mapping = profile["candidates"]
    if type(width) is not int or not 1 <= width <= 1024 or not mapping or not frames:
        raise ValueError("Provide candidate controls and at least one replay frame.")
    used = set()
    rules = {}
    for name, matches in mapping.items():
        if len(matches) != 1:
            raise ValueError(f"{name} needs one unambiguous candidate.")
        rule = matches[0]
        byte, mask, inverted = rule["byte"], int(rule["mask"], 16), rule["active_low"]
        if (type(byte) is not int or not 0 <= byte < width or mask not in {1,2,4,8,16,32,64,128}
                or type(inverted) is not bool or (byte, mask) in used):
            raise ValueError("Invalid or duplicate bit assignment.")
        used.add((byte, mask))
        rules[name] = (byte, mask, inverted)
    failures, singles, combinations, idle = [], set(), 0, 0
    for n, frame in enumerate(frames, 1):
        data = bytes.fromhex(frame["hex"])
        expected = set(frame["held"])
        if len(data) != width or not expected <= set(rules):
            raise ValueError(f"Check report length and labels at frame {n}.")
        observed = {name for name, (byte, mask, low) in rules.items() if bool(data[byte] & mask) != low}
        if expected != observed:
            failures.append(dict(frame=n, missing=sorted(expected-observed), unexpected=sorted(observed-expected)))
        elif len(expected) == 1:
            singles.update(expected)
        elif expected:
            combinations += 1
        else:
            idle += 1
    return dict(passed=bool(not failures and idle and combinations and singles == set(rules)),
                missing_individual_tests=sorted(set(rules)-singles), idle=idle,
                simultaneous=combinations, failures=failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("frames", type=Path)
    args = parser.parse_args()
    try:
        if max(args.profile.stat().st_size, args.frames.stat().st_size) > 4194304:
            raise ValueError("Split input files into chunks under 4 MiB.")
        result = replay(*(json.loads(p.read_text(encoding="utf-8-sig")) for p in (args.profile, args.frames)))
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
