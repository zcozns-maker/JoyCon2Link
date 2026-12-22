"""Curated support and local observations are deliberately separate."""
from dataclasses import dataclass
import sqlite3
from joycon2link.ble.dongles import ADAPTERS, TESTED_ID, T2UB_IDS
from joycon2link.input.hid_allow import DS4_PIDS, DUALSENSE_PIDS, is_virtual_instance
from joycon2link.output.families import family, TYPES


@dataclass(frozen=True)
class Device:
    key: str
    name: str
    status: str
    scope: str


def catalog(dongle=False):
    if dongle:
        rows = [Device(k,v,"Supported" if k == TESTED_ID else "Untested",
                       "Tested at 7.5 ms" if k == TESTED_ID else "Candidate for dedicated mode")
                for k,v in ADAPTERS.items()]
        rows += [Device(f"{v:04x}:{p:04x}", "Archer T2UB class", "Unsupported",
                        "Unstable dedicated Joy-Con link") for v,p in T2UB_IDS]
    else:
        rows = [Device("jc2", "Joy-Con 2", "Supported", "Wireless and USB grip"),
                Device("xbox", "Xbox / XInput", "Partial", "Native Windows input. Virtual capture restricted."),
                Device("cube","GameCube","Untested","Adapter dependent"),
                Device("steam","Original Steam Controller","Untested","Check Steam input separately"),
                Device("wavebird","WaveBird","Unsupported","No direct receiver-free route"),
                Device("guitar","Guitar Hero / Live","Untested","Receiver and model dependent")]
        for ids, name, scope in [(DS4_PIDS,"DualShock 4","HID input"),(DUALSENSE_PIDS,"DualSense","Standard controls"),
                ((0x2006,0x2007),"Joy-Con","Classic HID"),((0x2009,),"Switch Pro","HID input")]:
            for pid in sorted(ids):
                vid = "054c" if ids in (DS4_PIDS, DUALSENSE_PIDS) else "057e"
                rows.append(Device(f"{vid}:{pid:04x}",name,"Partial",scope+" / feedback needs testing"))
    return {r.key:r for r in rows}


def identity(r):
    vid,pid = r.get("vendor"),r.get("product")
    return f"{vid:04x}:{pid:04x}" if vid and pid else family(r)


def connected(rows):
    result = {}
    for r in rows:
        if not r.get("connected"):
            continue
        key = identity(r)
        if key == "generic":
            continue
        proof = "UCL reports received" if r.get("has_input") else "Linked, awaiting input"
        result[key] = (TYPES.get(family(r),"Unknown"), proof + " / " + r["source"])
    return result


def scan(dongle):
    if dongle:
        from joycon2link.ble.radio import enumerate_usb
        return {d.id_text:(d.product or "Bluetooth adapter","USB descriptor / " +
                    ("Bluetooth interface" if d.hci_interfaces() else "known USB ID"))
                for d in enumerate_usb() if d.hci_interfaces() or d.id_text in catalog(True)}
    import hid
    out = {}
    for item in hid.enumerate():
        if item.get("usage_page") != 1 or item.get("usage") not in (4,5,8):
            continue
        if is_virtual_instance(str(item.get("path", ""))):
            continue
        vid,pid = item.get("vendor_id"),item.get("product_id")
        if vid and pid:
            out[f"{vid:04x}:{pid:04x}"] = (item.get("product_string") or "HID gamepad","HID descriptor only")
    return out


def database(path, kind, record=None):
    db = sqlite3.connect(path, timeout=0.5)
    try:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS reports(
                kind TEXT, identity TEXT, model TEXT, evidence TEXT, run TEXT,
                recorded TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(kind, identity, run))""")
            if record:
                db.execute("INSERT INTO reports(kind,identity,model,evidence,run) VALUES(?,?,?,?,?)",
                           (kind,*record))
            return list(db.execute("SELECT identity,model,evidence,run FROM reports WHERE kind=? ORDER BY rowid",
                                   (kind,)))
    finally:
        db.close()

