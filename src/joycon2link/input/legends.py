"""Physical control names. Never convert a raw axis number without its device map."""
from joycon2link.input.hid_allow import DS4_PIDS, DUALSENSE_PIDS, NINTENDO_PIDS
from joycon2link.protocol.report import Button

FAMILIES = {"auto":"Automatic", "switch":"Nintendo Switch", "ds4":"DualShock 4",
            "dualsense":"DualSense", "ps3":"DualShock 3", "xbox":"Xbox",
            "x360":"Xbox 360", "cube":"GameCube", "classic":"Start / Select",
            "generic":"Generic"}
BASE = {b.name: b.name for b in Button}
BASE.update(STICK_L="L Stick Click", STICK_R="R Stick Click", MINUS="Minus", PLUS="Plus",
            HOME="Home", CAPTURE="Capture", CHAT="C", SL_L="SL", SL_R="SL", SR_L="SR", SR_R="SR",
            UP="D-pad Up", DOWN="D-pad Down", LEFT="D-pad Left", RIGHT="D-pad Right")
PS = dict(A="×", B="○", Y="□", X="△", L="L1", R="R1", ZL="L2", ZR="R2",
          STICK_L="L3", STICK_R="R3", HOME="PS", PLUS="Options", CAPTURE="Touch Pad Click")
XB = dict(L="LB", R="RB", ZL="LT", ZR="RT", PLUS="Menu", MINUS="View", HOME="Xbox", CAPTURE="Share")
FACES = dict(A="B", B="A", X="Y", Y="X")


def detect(row):
    vid, pid = row.get("vendor"), row.get("product")
    if vid == 0x054c and pid in DUALSENSE_PIDS:
        return "dualsense"
    if vid == 0x054c and pid in DS4_PIDS:
        return "ds4"
    if vid == 0x045e:
        return "x360" if pid == 0x028e else "xbox"
    if row.get("model") == "gamecube":
        return "cube"
    if (row.get("source") in ("ble", "winrt", "usb", "bluez") or
            (vid == 0x057e and pid in NINTENDO_PIDS) or row.get("kind") in ("pro", "joycon")):
        return "switch"
    return "generic"


def legends(row, family="auto", custom=None):
    family = detect(row) if family == "auto" else family
    names = BASE.copy()
    sdl = row.get("address", "").startswith("sdl:")
    if family == "switch":
        names.update(MINUS="−", PLUS="+")
        if sdl:
            names.update(FACES)
        if row.get("model") == "left":
            names.update(UP="↑", DOWN="↓", LEFT="←", RIGHT="→")
    elif family in ("ds4", "dualsense", "ps3"):
        names.update(PS, MINUS="Create" if family == "dualsense" else "Share")
        if sdl:
            names["CAPTURE"] = "Mic" if family == "dualsense" else "Misc"
        if family == "ps3":
            names.update(PLUS="Start", MINUS="Select", CAPTURE="Misc")
    elif family in ("xbox", "x360"):
        names.update(XB)
        if family == "x360":
            names.update(MINUS="Back", PLUS="Start", HOME="Guide")
    elif family == "cube":
        names.update(PLUS="Start / Pause", ZR="Z")
    elif family in ("classic", "generic"):
        names.update(MINUS="Select", PLUS="Start")
    if custom:
        names.update({k: v for k, v in custom.items() if k in names and isinstance(v, str) and v.strip()})
    return names


def held(row, names):
    if not row.get("connected", True):
        return []
    bits = row.get("physical_buttons", row.get("buttons", 0))
    labels = [names[b.name] for b in Button if int(b) & bits]
    for side, stick in (("L", "left_stick"), ("R", "right_stick")):
        x, y = row.get(stick) or (0, 0)
        if max(abs(x), abs(y)) >= .5:
            direction = ("Right" if x > 0 else "Left") if abs(x) > abs(y) else ("Up" if y > 0 else "Down")
            labels.append(f"{side} Stick {direction}")
    return labels


def capabilities(row):
    if row.get("address", "").startswith("sdl:"):
        route = "SDL3"
    else:
        route = {"usb":"USB grip", "hid":"HID", "ble":"Dedicated Bluetooth",
                 "winrt":"Windows Bluetooth", "bluez":"BlueZ"}.get(row.get("source"), "Unknown")
    seen = []
    if row.get("motion") and row.get("motion_available") is not False:
        seen.append("motion")
    if row.get("touches"):
        seen.append("touch")
    if row.get("battery_mv"):
        seen.append("battery")
    if any(row.get("triggers") or ()):
        seen.append("trigger values")
    return route, seen
