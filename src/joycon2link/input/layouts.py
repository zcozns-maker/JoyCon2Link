"""Opt-in digital remapping after HID / SDL decoding. No device communication."""
from dataclasses import dataclass
from hashlib import sha256
import json

from joycon2link.protocol.report import Button

# Analog triggers retain their native analog + digital relationship.
KEYS = ("A", "B", "X", "Y", "L", "R", "STICK_L", "STICK_R", "MINUS", "PLUS",
        "HOME", "CAPTURE", "UP", "DOWN", "LEFT", "RIGHT", "GL", "GR")
PRESETS = {
    "Original": {},
    "Swap A/B and X/Y": {"A":"B", "B":"A", "X":"Y", "Y":"X"},
    "Swap shoulders": {"L":"R", "R":"L"},
    "Rear buttons as stick clicks": {"GL":"STICK_L", "GR":"STICK_R"},
}


def device_key(address):
    return sha256(address.encode("utf8")).hexdigest()


@dataclass(frozen=True)
class Layout:
    clear: int
    routes: tuple[tuple[int, int], ...]
    names: tuple[tuple[str, str], ...]

    def apply(self, buttons):
        # Evaluate against the original bits, so simultaneous swaps never cascade.
        result = int(buttons) & ~self.clear
        for source, target in self.routes:
            if buttons & source:
                result |= target
        return result


def compile_layout(mapping):
    if not isinstance(mapping, dict):
        raise ValueError("Expected a button layout")
    clear, routes, names = 0, [], []
    for src, dst in mapping.items():
        if src not in KEYS or dst not in (*KEYS, "Off"):
            raise ValueError("Invalid button")
        if src != dst:
            bit = int(Button[src])
            clear |= bit
            routes.append((bit, 0 if dst == "Off" else int(Button[dst])))
            names.append((src, dst))
    return Layout(clear, tuple(routes), tuple(names))


def load_layouts(settings):
    out = {}
    for key in settings.childKeys():
        if len(key) != 64:
            continue
        try:
            out[key] = compile_layout(json.loads(settings.value(key)))
        except (ValueError, TypeError, RecursionError):
            continue
    return out


def save_layout(settings, address, mapping):
    layout = compile_layout(mapping)
    key = device_key(address)
    if layout.names:
        settings.setValue(key, json.dumps(dict(layout.names)))
    else:
        settings.remove(key)
    settings.sync()
    if settings.status() != settings.Status.NoError:
        raise OSError("Could not save this controller layout.")
    return layout
