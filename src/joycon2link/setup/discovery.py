"""Bounded, read-only discovery. Filename matches are candidates only."""
from pathlib import Path
import os

NAMES = {
    "Lichii": ("lichii",), "Eden": ("eden", "eden-qt"), "Eglantine": ("eglantine",),
    "Dolphin": ("dolphin", "dolphin-emu"), "Cemu": ("cemu",),
    "PCSX2": ("pcsx2", "pcsx2-qt", "pcsx2-qtx64-avx2", "pcsx2-qtx64-sse4"),
    "RetroArch": ("retroarch", "retroarch.cfg"), "DuckStation": ("duckstation-qt-x64-release", "duckstation-qt"),
    "RPCS3": ("rpcs3",), "Xenia Canary": ("xenia_canary",), "Xenia": ("xenia",),
    "PPSSPP": ("ppssppwindows64", "ppsspp", "ppssppqt"), "Azahar": ("azahar",),
    "Flycast": ("flycast",), "MAME": ("mame", "mame64"), "xemu": ("xemu",),
    "melonDS": ("melonds",), "Ryujinx": ("ryujinx", "ryujinx.ava"),
}


def identify(filename):
    name = filename.casefold()
    for suffix in (".exe", ".appimage"):
        if name.endswith(suffix):
            name = name[:-len(suffix)]
            break
    return next((app for app, names in NAMES.items() if name in names), None)


def discover(root, limit=3000, depth=2):
    root = Path(root)
    if not root.is_dir():
        raise ValueError("Choose an emulator directory.")
    pending = [(root, 0)]
    results = []
    while pending:
        folder, level = pending.pop()
        try:
            with os.scandir(folder) as entries:
                for item in entries:
                    if limit <= 0:
                        return sorted(results), True
                    limit -= 1
                    if item.is_symlink() or getattr(item, "is_junction", lambda: False)():
                        continue
                    if item.is_dir(follow_symlinks=False):
                        if level < depth and not item.name.startswith(".") and item.name.lower() not in {
                            "roms", "games", "saves", "nand", "keys", "screenshots", "cache", "shadercache"}:
                            pending.append((Path(item.path), level+1))
                    elif item.is_file(follow_symlinks=False):
                        app = identify(item.name)
                        if app:
                            results.append((app, item.path))
        except OSError:
            if folder == root:
                raise
    return sorted(results), False
