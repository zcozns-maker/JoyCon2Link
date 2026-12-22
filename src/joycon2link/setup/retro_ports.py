"""Reversible edits of existing RetroArch player indices only."""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import tempfile
import uuid


@dataclass(frozen=True)
class Change:
    path: Path
    before: bytes
    after: bytes
    summary: tuple[str, ...]


def read_config(path):
    path = Path(path).absolute()
    if path.name.lower() != "retroarch.cfg" or path.is_symlink() or not path.is_file():
        raise ValueError("Select a regular retroarch.cfg file.")
    if path.stat().st_size > 4_194_304 or path.stat().st_nlink != 1:
        raise ValueError("Large or linked configuration is unsupported.")
    data = path.read_bytes()
    if b"\0" in data:
        raise ValueError("Expected a text configuration.")
    data.decode("utf-8-sig")
    return path, data


def preview(path, ports):
    path, original = read_config(path)
    if not 1 <= len(ports) <= 8 or any(type(v) is not int or not 0 <= v <= 15 for v in ports):
        raise ValueError("Select one to eight valid device indices.")
    if len(set(ports)) != len(ports):
        raise ValueError("Assign a different device to each player.")
    if re.search(rb"(?im)^[ \t]*#include\b", original.removeprefix(b"\xef\xbb\xbf")):
        raise ValueError("Includes require manual setup.")
    data = original.removeprefix(b"\xef\xbb\xbf")
    summary = []
    for n, new in enumerate(ports, 1):
        key = f"input_player{n}_joypad_index".encode()
        if len(re.findall(rb"(?im)^[ \t]*" + key + rb"\b", data)) != 1:
            raise ValueError(f"Missing or duplicate index for P{n}. Configure it in RetroArch first.")
        match = re.search(rb'(?m)^[ \t]*' + key + rb'[ \t]*=[ \t]*("?)([0-9]{1,3})\1[ \t]*(?:#[^\r\n]*)?\r?$', data)
        if not match:
            raise ValueError(f"Unsupported index format for P{n}.")
        old = int(match[2])
        if old != new:
            summary.append(f"P{n}   device {old} -> {new}")
            data = data[:match.start(2)] + str(new).encode() + data[match.end(2):]
    if original.startswith(b"\xef\xbb\xbf"):
        data = b"\xef\xbb\xbf" + data
    return Change(path, original, data, tuple(summary))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def commit(change):
    path = change.path
    if change.before == change.after:
        raise ValueError("Already configured.")
    if read_config(path)[1] != change.before:
        raise ValueError("Settings changed. Preview again.")
    backup = path.with_name(f"{path.name}.jc2l-{uuid.uuid4().hex}-{digest(change.before)}-{digest(change.after)}.bak")
    # Keep the backup private even in shared directories.
    with os.fdopen(os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(change.before)
        f.flush()
        os.fsync(f.fileno())
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
    try:
        with temp.open("wb") as f:
            f.write(change.after)
            f.flush()
            os.fsync(f.fileno())
        temp.chmod(path.stat().st_mode & 0o777)
        if read_config(path)[1] != change.before:
            raise ValueError("Settings changed during backup. Preview again.")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return backup


def restore_preview(path, backup):
    path, current = read_config(path)
    backup = Path(backup).absolute()
    name = re.fullmatch(re.escape(path.name) + r"\.jc2l-[a-f0-9]{32}-([a-f0-9]{64})-([a-f0-9]{64})\.bak", backup.name)
    if (not name or backup.parent != path.parent or backup.is_symlink()
            or not backup.is_file() or backup.stat().st_size > 4_194_304):
        raise ValueError("Choose a UCL or JC2L backup beside this file.")
    previous = backup.read_bytes()
    if digest(previous) != name[1] or digest(current) != name[2]:
        raise ValueError("Backup or active settings have changed. Automatic restore stopped.")
    def masked(data):
        return re.sub(rb'(?m)^([ \t]*input_player[1-8]_joypad_index[ \t]*=[ \t]*"?)[0-9]{1,3}(?="?[,]?[ \t]*(?:#.*)?\r?$)',
                      rb"\1INDEX", data.removeprefix(b"\xef\xbb\xbf"))
    if masked(current) != masked(previous) or current.startswith(b"\xef\xbb\xbf") != previous.startswith(b"\xef\xbb\xbf"):
        raise ValueError("Unrelated settings differ.")
    return Change(path, current, previous, ("Restore the original settings from this backup.",))
