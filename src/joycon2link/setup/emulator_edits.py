"""Selective edits for existing player profiles. No process or registry changes."""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import tempfile
from xml.etree import ElementTree as ET

from joycon2link.setup.lichii import LichiiMappings, _controls

FILES = {"Dolphin": "GCPadNew.ini WiimoteNew.ini", "Cemu": "controller*.xml",
         "PCSX2": "PCSX2.ini", "Eden": "qt-config.ini", "Eglantine": "qt-config.ini"}
SWITCH = ("Eden", "Eglantine")


@dataclass(frozen=True)
class Edit:
    path: Path
    before: bytes
    after: bytes
    description: str


def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Choose a regular, unlinked configuration file.")
    with path.open("rb") as f:
        data = f.read(4_194_305)
    if len(data) > 4_194_304 or b"\0" in data:
        raise ValueError("Expected a UTF-8 configuration up to 4 MiB.")
    data.decode("utf-8-sig")
    return data


def target(app, path):
    path = Path(path).absolute()
    if app not in FILES or not any(path.match(name) for name in FILES[app].split()):
        raise ValueError("Unexpected configuration filename.")
    if app == "Cemu" and not re.fullmatch(r"controller[0-7]\.xml", path.name, re.I):
        raise ValueError("Choose an active controller0.xml through controller7.xml.")
    return path


def section(text, name):
    headers = list(re.finditer(r"(?m)^\[([^\]\r\n]+)\][ \t]*\r?$", text))
    matches = [i for i,m in enumerate(headers) if m[1].lower() == name.lower()]
    if len(matches) != 1:
        raise ValueError(f"Expected one [{name}] section. Set up the player in the emulator first.")
    i = matches[0]
    start = headers[i].end()
    end = headers[i+1].start() if i+1 < len(headers) else len(text)
    return text[:start], text[start:end], text[end:]


def update_fields(body, updates):
    for key, value in updates.items():
        pattern = re.compile(r"(?im)^([ \t]*" + re.escape(key) + r"[ \t]*=[ \t]*)([^\r\n]*)")
        hits = list(pattern.finditer(body))
        if len(hits) != 1:
            raise ValueError(f"Expected one {key} entry. Unsupported or incomplete profile.")
        hit = hits[0]
        body = body[:hit.start(2)] + value + body[hit.end(2):]
    return body


def switch_fields(body, cfg, grip, motion_only):
    if not cfg.dsu_enable or cfg.lichii_direct:
        raise ValueError("Use Manual output and enable DSU before preparing this profile.")
    if cfg.dsu_host not in ("localhost", "127.0.0.1", "0.0.0.0") or not 1 <= cfg.dsu_port <= 65535:
        raise ValueError("Use a local IPv4 DSU endpoint.")
    current = re.findall(r'(?m)^udp_input_servers=([^\r\n]*)', body)
    if len(current) != 1:
        raise ValueError("Unsupported DSU server settings.")
    servers = [s.strip() for s in current[0].strip().strip('"').split(",") if s.strip()]
    if any(not re.fullmatch(r"[\w.-]+:[0-9]{1,5}", s) for s in servers):
        raise ValueError("Unsupported DSU server list.")
    endpoints = [(host.casefold(), int(port)) for host, port in
                 (s.rsplit(":", 1) for s in servers)]
    if len(set(endpoints)) != len(endpoints) or any(not 1 <= p <= 65535 for _, p in endpoints):
        raise ValueError("Resolve duplicate or invalid UDP servers in the emulator first.")
    mapping = LichiiMappings(cfg, servers)
    updates = {"udp_input_servers": '"'+",".join(mapping.servers)+'"',
               "enable_udp_controller": "true", "motion_enabled": "true"}
    for key in list(updates):
        updates[key+"\\default"] = "false"
    players = []
    for index, assignment in enumerate(mapping.active_players(grip)):
        if not assignment:
            continue
        players.append(f"P{index+1}")
        for key,value in _controls(assignment, prefix=f"player_{index}_").items():
            if not motion_only or "_motion" in key:
                updates[key] = value
    return updates, " + ".join(players)


def cemu(text, player, index, path):
    if path.stem.lower() != f"controller{player-1}":
        raise ValueError("The controller filename does not match the selected player.")
    if "<!" in text:
        raise ValueError("Use a standard Cemu profile without declarations or comments.")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("Invalid Cemu XML.") from exc
    nodes = root.findall("controller")
    if (root.tag != "emulated_controller" or len(nodes) != 1 or
            len(nodes[0].findall("api")) != 1 or len(nodes[0].findall("display_name")) > 1 or
            nodes[0].findtext("api") != "XInput" or len(nodes[0].findall("uuid")) != 1):
        raise ValueError("Select a profile with exactly one XInput controller.")
    old = nodes[0].findtext("uuid")
    if old not in ("0", "1", "2", "3") or text.count("<uuid>") != 1:
        raise ValueError("Unsupported XInput identifier.")
    start, opening, rest = text.partition("<controller>")
    body, closing, end = rest.partition("</controller>")
    marker = f"<uuid>{old}</uuid>"
    if (not opening or not closing or text.count(opening) != 1 or
            marker not in body or "<?" in body or len(nodes[0].find("uuid"))):
        raise ValueError("Use a standard numeric Cemu identifier.")
    body = body.replace(marker, f"<uuid>{index}</uuid>")
    label = f"Controller {int(old)+1}"
    if nodes[0].findtext("display_name") == label and body.count("<display_name>") == 1:
        body = body.replace(f"<display_name>{label}</display_name>",
                            f"<display_name>Controller {index+1}</display_name>")
    changed = start + opening + body + closing + end
    if ET.fromstring(changed).findtext("controller/uuid") != str(index):
        raise ValueError("Could not verify the new Cemu identifier.")
    return changed, f"P{player} XInput index {old} → {index}"


def preview(app, path, player, index, cfg, grip, motion_only=True):
    path = target(app, path)
    limit = 2 if app in SWITCH else 4
    if (type(player) is not int or not 1 <= player <= limit or
            type(index) is not int or not 0 <= index <= 3):
        raise ValueError("Select a player and index 0–3.")
    before = read(path)
    text = before.decode("utf-8-sig")
    if app == "Cemu":
        changed, summary = cemu(text, player, index, path)
    else:
        key = "Controls"
        if app == "Dolphin":
            key = ("Wiimote" if path.name.lower().startswith("wiimote") else "GCPad") + str(player)
        if app == "PCSX2":
            key = f"Pad{player}"
        head, body, tail = section(text, key)
        if app in SWITCH:
            fields, players = switch_fields(body, cfg, grip, motion_only)
            body = update_fields(body, fields)
            action = "motion only" if motion_only else "replace buttons, sticks, type, connection and motion"
            names = [k for k in fields if not k.endswith("\\default")]
            summary = f"{players} · {grip['layout']} · {action}. Enable UDP and motion globally."
            summary += f"\n{len(names)} settings targeted. Local DSU port {cfg.dsu_port}."
        elif app == "Dolphin":
            match = re.search(r"(?m)^Device[ \t]*=[ \t]*((?:WGInput|XInput|SDL)/)(\d+)(/[^\r\n]+)", body)
            if re.search(r"(?:WGInput|XInput|SDL)/[0-9]+/", re.sub(r"(?m)^Device[ \t]*=.*$", "", body)):
                raise ValueError("Explicit device bindings need manual setup.")
            if not match:
                raise ValueError("Choose a pad already mapped via WGInput, SDL or XInput.")
            body = update_fields(body, {"Device": match[1]+str(index)+match[3]})
            summary = f"{key} · {match[1][:-1]} device {match[2]} → {index}"
        else:
            pattern = re.compile(r"(?m)^([ \t]*[\w]+[ \t]*=[ \t]*)(SDL|XInput)-([0-9]+)(?=/)")
            routes = {(m[2],m[3]) for m in pattern.finditer(body)}
            if len(routes) != 1:
                raise ValueError("Choose a port with one existing SDL or XInput source.")
            backend, old = routes.pop()
            if any(len(re.findall(r"(?:SDL|XInput)-\d+/", line)) > 1 for line in body.splitlines()):
                raise ValueError("Composite bindings need manual setup.")
            changed_body, count = pattern.subn(lambda m: m[1]+backend+"-"+str(index), body)
            if count != len(re.findall(r"(?:SDL|XInput)-\d+/", body)):
                raise ValueError("Unrecognized binding. Use manual setup.")
            body = changed_body
            summary = f"{key} · {count} {backend} bindings · device {old} → {index}"
        changed = head + body + tail
    encoding = "utf-8-sig" if before.startswith(b"\xef\xbb\xbf") else "utf-8"
    return Edit(path, before, changed.encode(encoding), summary)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def restore(app, path, backup):
    path = target(app, path)
    backup = Path(backup).absolute()
    match = re.fullmatch(re.escape(path.name)+r"\.ucl-[a-zA-Z0-9_-]+-([0-9a-f]{64})-([0-9a-f]{64})\.bak", backup.name)
    if not match or backup.parent != path.parent:
        raise ValueError("Select a matching UCL backup beside this configuration.")
    before, previous = read(path), read(backup)
    if digest(previous) != match[1] or digest(before) != match[2]:
        raise ValueError("Settings or backup changed. Restore stopped to protect later edits.")
    return Edit(path, before, previous, f"Restore the complete file from {backup.name}")


def apply(edit):
    if edit.before == edit.after:
        raise ValueError("Settings already match.")
    path = edit.path
    if read(path) != edit.before:
        raise ValueError("Settings changed. Review again.")
    suffix = f"-{digest(edit.before)}-{digest(edit.after)}.bak"
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name+".ucl-", suffix=suffix, delete=False) as backup:
        backup.write(edit.before)
        backup.flush()
        os.fsync(backup.fileno())
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            temp = Path(f.name)
            f.write(edit.after)
            f.flush()
            os.fsync(f.fileno())
        temp.chmod(path.stat().st_mode & 0o777)
        if read(path) != edit.before:
            raise ValueError("Settings changed during backup. Review again.")
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)
    return Path(backup.name)
