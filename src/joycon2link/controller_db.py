"""Offline mapping evidence, independent of device authorization and local tests."""
from dataclasses import dataclass
from functools import cached_property, lru_cache
from pathlib import Path
import re
import sys

from joycon2link.config import resource_root

# These describe SDL's logical bindings, not physical hardware or capabilities.
# An axis can be mapped from buttons and a trigger may be digital.
_AXES = {"leftx", "lefty", "rightx", "righty"}
_PADDLES = {"paddle1", "paddle2", "paddle3", "paddle4"}
_GROUPS = {
    "Face buttons": {"a", "b", "x", "y"},
    "D-pad": {"dpup", "dpright", "dpdown", "dpleft"},
    "Left stick axes": {"leftx", "lefty"},
    "Right stick axes": {"rightx", "righty"},
    "Stick clicks": {"leftstick", "rightstick"},
    "Triggers": {"lefttrigger", "righttrigger"},
    "Shoulders": {"leftshoulder", "rightshoulder"},
    "Guide button": {"guide"},
    "Start and back": {"start", "back"},
    "Four paddles": _PADDLES,
    "Touchpad button": {"touchpad"},
}
FEATURES = (*_GROUPS, "Paddles")
_CONTROLS = set.union(*_GROUPS.values(), _PADDLES, {"start", "back"},
                      {f"misc{i}" for i in range(1, 7)})
_BINDING = re.compile(r"(?:b[0-9]+|[+-]?a[0-9]+~?|h[0-9]+\.(?:[1-9]|1[0-5]))")


@dataclass(frozen=True)
class Mapping:
    guid: str
    name: str
    platform: str
    hardware_id: str
    line: str

    @cached_property
    def controls(self) -> frozenset[str]:
        """Complete logical controls, including axes bound in two halves."""
        bound = set()
        for field in self.line.split(",")[2:]:
            key, _, value = field.partition(":")
            if (key in _CONTROLS or (key.startswith(("+", "-")) and key[1:] in _AXES)) and _BINDING.fullmatch(value):
                bound.add(key)
        full = bound & _CONTROLS
        full.update(axis for axis in _AXES if "+" + axis in bound and "-" + axis in bound)
        return frozenset(full)

    @cached_property
    def features(self) -> tuple[str, ...]:
        """Groups require every listed control, except paddles where any qualifies."""
        groups = [name for name, required in _GROUPS.items() if required <= self.controls]
        if _PADDLES & self.controls:
            groups.append("Paddles")
        return tuple(groups)


def hardware_id(guid):
    if not re.fullmatch(r"(03|05)00[0-9a-f]{8}0000[0-9a-f]{4}0000[0-9a-f]{8}", guid):
        return ""
    raw = bytes.fromhex(guid)
    vid, pid = (int.from_bytes(raw[i:i+2], "little") for i in (4, 8))
    return f"{vid:04x}:{pid:04x}" if vid and pid else ""


def parse(lines):
    for raw in lines:
        line = raw.rstrip("\r\n")
        fields = line.split(",", 2)
        if len(fields) != 3 or not fields[1]:
            continue
        guid, name, bindings = fields
        if guid != "xinput" and not re.fullmatch("[0-9a-f]{32}", guid):
            continue
        platform = next((x[9:] for x in bindings.split(",") if x.startswith("platform:")), "")
        if platform:
            yield Mapping(guid, name, platform, hardware_id(guid), line)


@lru_cache(maxsize=1)
def catalog_dir():
    paths = [resource_root() / "core/catalog"]
    if not getattr(sys, "frozen", False):
        paths.append(Path(sys.prefix) / "share/UCLCore/catalog")
    for directory in paths:
        if (directory / "gamecontrollerdb.txt").is_file():
            return directory
    return None


@lru_cache(maxsize=1)
def mappings():
    directory = catalog_dir()
    if directory:
        with (directory / "gamecontrollerdb.txt").open(encoding="utf-8") as handle:
            return tuple(parse(handle))
    return ()


def search(query="", platform="", *, feature="", control=""):
    term = query.casefold().strip()
    key = control.casefold().strip()
    for row in mappings():
        if platform and platform.casefold() != row.platform.casefold():
            continue
        if feature and feature not in row.features:
            continue
        if key and key not in row.controls:
            continue
        if (term in f"{row.hardware_id} {row.name} {row.guid} {row.platform}".casefold()
                or any(term in group.casefold() for group in row.features)
                or any(term in name for name in row.controls)):
            yield row


@dataclass(frozen=True)
class Reference:
    hardware_id: str
    family: str
    name: str
    source: str


@lru_cache(maxsize=1)
def references():
    directory = catalog_dir()
    if not directory or not (directory / "devices.txt").is_file():
        return ()
    with (directory / "devices.txt").open(encoding="utf-8") as handle:
        return tuple(Reference(*line.rstrip("\n").split("\t"))
                     for line in handle if not line.startswith("#") and line.count("\t") == 3)


@lru_cache(maxsize=1)
def hardware_index():
    """Keep upstream aliases. Supplement them with unique mapping-only IDs and names."""
    rows = list(references())
    seen = {(row.hardware_id, row.name) for row in rows}
    for mapping in mappings():
        key = mapping.hardware_id, mapping.name
        if mapping.hardware_id and key not in seen:
            rows.append(Reference(mapping.hardware_id, "Community mapping", mapping.name, "gamecontrollerdb.txt"))
            seen.add(key)
    return tuple(rows)


def devices(query=""):
    term = query.casefold().strip()
    for row in hardware_index():
        if term in f"{row.hardware_id} {row.name} {row.family}".casefold():
            yield row
