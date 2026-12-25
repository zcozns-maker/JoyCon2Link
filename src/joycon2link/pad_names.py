"""Readable pad names for the cards and the device list.

Windows reports no useful vendor string for most Bluetooth pads: a DualShock 4
is "Wireless Controller" and a PDP Switch-style pad is "Wireless Gamepad".
The person asked for names that say which pad it is instead.
"""

from __future__ import annotations

SONY_VID = 0x054C
NINTENDO_VID = 0x057E

DUALSENSE_PIDS = {0x0CE6, 0x0DF2}
DS4_PIDS = {0x05C4, 0x09CC, 0x0BA0}

def pad_label(name: str, vendor: int = 0, product: int = 0, kind: str = "") -> str:
    """Use hardware IDs or a decoded protocol before interpreting generic names."""
    text = (name or "").strip()
    if vendor == SONY_VID:
        if product in DUALSENSE_PIDS:
            return "DualSense"
        if product in DS4_PIDS:
            return "DS4"
    if vendor == NINTENDO_VID and product in {0x2009, 0x2069}:
        return "Pro Controller"
    if text.lower() in {"dualshock 4", "dualshock4"}:
        return "DS4"
    if kind == "pro" and text.lower() in {"", "gamepad", "wireless gamepad", "pro controller"}:
        return "Pro Controller"
    return text
