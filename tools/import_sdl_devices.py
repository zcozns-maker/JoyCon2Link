"""Convert public SDL device descriptions into a reference index, never an allow-list."""
import argparse
from pathlib import Path
import re

IDS = r"\(\s*0x([0-9a-fA-F]{4}),\s*0x([0-9a-fA-F]{4})\s*\)"
GROUPS = {"arcadestick": "Arcade stick", "flightstick": "Flight stick",
          "gamecube": "GameCube", "throttle": "Throttle", "wheel": "Wheel"}


def records(joystick, controllers):
    for group, body in re.findall(r"static Uint32 initial_(\w+)_devices\[\] = \{(.*?)\};", joystick, re.S):
        if group not in GROUPS:
            continue
        for m in re.finditer(r"^ *MAKE_VIDPID" + IDS + r",? *// *(.+)$", body, re.M):
            vid, pid, name = m.groups()
            yield f"{vid}:{pid}".lower(), GROUPS[group], name.strip(), "SDL_joystick.c"
    pattern = r"^[ \t]*\{ MAKE_CONTROLLER_ID" + IDS + r",\s*k_eControllerType_(\w+),[^\n]*?\},?\s*//[ \t]*(.+)$"
    for m in re.finditer(pattern, controllers, re.M):
        vid, pid, family, name = m.groups()
        if not int(vid, 16) or not int(pid, 16):
            continue
        yield f"{vid}:{pid}".lower(), family, name.strip(), "controller_list.h"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("joystick", type=Path)
    parser.add_argument("controllers", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = sorted(set(records(args.joystick.read_text(encoding="utf-8"),
                              args.controllers.read_text(encoding="utf-8"))))
    if not rows or any(not s or "\t" in s or "\n" in s for row in rows for s in row):
        raise ValueError("Check the upstream format before import")
    with args.output.open("w", encoding="utf-8", newline="") as out:
        out.write("# UCL adaptation of SDL device lists. See source.json and SDL-NOTICES.txt.\n")
        for row in rows:
            out.write("\t".join(row) + "\n")
    print(f"{len(rows)} reference records")


if __name__ == "__main__":
    main()
