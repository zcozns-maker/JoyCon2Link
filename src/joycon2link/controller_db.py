"""Offline mapping evidence, independent of device authorization and local tests."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re
import sys

from joycon2link.config import resource_root


@dataclass(frozen=True)
class Mapping:
    guid: str
    name: str
    platform: str
    hardware_id: str
    line: str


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
def mappings():
    paths = [resource_root() / "core/catalog"]
    if not getattr(sys, "frozen", False):
        paths.append(Path(sys.prefix) / "share/UCLCore/catalog")
    for directory in paths:
        try:
            with (directory / "gamecontrollerdb.txt").open(encoding="utf-8") as handle:
                return tuple(parse(handle))
        except (OSError, UnicodeError):
            continue
    return ()


def search(query="", platform=""):
    term = query.casefold().strip()
    for row in mappings():
        if platform and platform.casefold() != row.platform.casefold():
            continue
        if term in f"{row.hardware_id} {row.name} {row.guid} {row.platform}".casefold():
            yield row
