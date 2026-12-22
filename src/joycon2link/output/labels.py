"""Opt-in, read-only label discovery. No gameplay samples or persistent IDs."""
import json
import socket
from joycon2link.input.layouts import device_key
from joycon2link.protocol.ids import Model
from joycon2link.protocol.report import Button
from joycon2link.output.sideways import remap_sideways_buttons, sideways_stick
from joycon2link.output.families import family, TYPES, resolve

ENDPOINT = ("127.0.0.1", 26773)
REQUEST = b"UCL-LABELS/1"


def describe(hub, row, labels):
    kind = family(row)
    layout = hub.pad_layouts.get(device_key(row["address"]))
    routes = dict(layout.names) if layout and row["source"] == "hid" else {}
    sources = {}
    side = row["model"]
    if side in ("left","right"):
        available = ("UP DOWN LEFT RIGHT MINUS CAPTURE SL_L SR_L L ZL STICK_L GL" if side=="left"
                     else "A B X Y PLUS HOME CHAT SL_R SR_R R ZR STICK_R GR")
        labels = {k:v for k,v in labels.items() if k in available.split()}
    sideways = side in ("left","right") and row.get("mode") == "sideways"
    if sideways:
        model = Model.LEFT if side == "left" else Model.RIGHT
        extra = hub._sideways_turn(model)
    for key, name in labels.items():
        target = routes.get(key, key)
        if sideways and target != "Off":
            mapped = remap_sideways_buttons(model, Button[target], extra)
            if not mapped:
                continue
            target = mapped.name
        if target != "Off":
            sources.setdefault(target, []).append(key)
    directions = {}
    for stick in ("L", "R"):
        if (stick == "L" and side == "right") or (stick == "R" and side == "left"):
            continue
        output = "L" if row.get("mode") in ("sideways","single") else stick
        vectors = {(1,0):"Right",(-1,0):"Left",(0,1):"Up",(0,-1):"Down"}
        for (x,y),direction in vectors.items():
            mapped = sideways_stick(model,x,y,extra) if sideways else (x,y)
            directions[output+"_"+vectors[mapped].upper()] = stick+" Stick "+direction
    return dict(sticks=directions, family=kind, model=TYPES.get(kind, kind), hand=row["model"],
                slot=row.get("dsu_slot"), grip=row.get("mode"), source=row["source"],
                preferred_virtual=resolve(kind, hub.cfg.translations, hub.cfg.virtual),
                labels={k:v[:64] for k,v in labels.items()}, sources=sources)


def packet(hub, names):
    items = [describe(hub, r, names(hub, r)) for r in hub.snapshot().controllers if r["connected"]]
    raw = json.dumps(dict(version=1, devices=items), ensure_ascii=False, separators=(",",":")).encode()
    return raw if len(raw) <= 60000 else b'{"version":1,"error":"response too large"}'


class LabelService:
    def __init__(self):
        self.sock = None
        self.failed = False

    def close(self):
        if self.sock:
            self.sock.close()
        self.sock = None

    def tick(self, hub, names):
        if not hub.cfg.share_labels:
            self.close()
            self.failed = False
            return
        if self.failed:
            return
        try:
            if not self.sock:
                self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.sock.bind(ENDPOINT)
                self.sock.setblocking(False)
            data = None
            for _ in range(4):
                request, addr = self.sock.recvfrom(65535)
                if addr[0] == ENDPOINT[0] and request == REQUEST:
                    if data is None:
                        data = packet(hub, names)
                    self.sock.sendto(data, addr)
        except (BlockingIOError, ConnectionResetError):
            pass
        except OSError as exc:
            self.close()
            self.failed = True
            hub.note(f"Local labels unavailable. Turn sharing off and on to retry. {exc}")

