"""Single owner for each exposed gamepad interface. No radio changes."""
from joycon2link.input.hid_allow import (
    BLUETOOTH_HID_SERVICE,
    admit_hid,
    is_virtual_instance,
)


def owner(cfg, vid, pid, path, name=""):
    # Steam Virtual Gamepad can be exposed without a Steam handle.
    # Keep physical Valve devices eligible, including the Steam Controller.
    if (vid, pid) == (0x28de, 0x11ff):
        return "blocked"
    if not path:
        return "unknown"
    identity = f"{name} {path}".lower()
    if any(tag in identity for tag in
           ("virtual", "vigem", "joycon2link", "ucl gamepad", "uinput", "vxbox")):
        return "blocked"
    if not vid or not pid:
        # A Bluetooth pad Windows has no vendor entry for enumerates 0000:0000
        # over the Bluetooth HID service. Do not reject it here: fall through so
        # the virtual-pad and allow-list checks decide, the same as any other pad.
        if BLUETOOTH_HID_SERVICE not in path.lower():
            return "unknown"
    if vid == 0x045e or "&ig_" in path.lower():
        return "native"
    if is_virtual_instance(path):
        return "blocked"
    if vid == 0x057e and pid in (0x2066, 0x2067):
        return "grip"
    if cfg.hid_enable and admit_hid(vid, pid, path, extra=cfg.hid_allow)[0]:
        return "hid"
    if (vid, pid) == (0x054c, 0x05c4):
        return "native"
    if cfg.sdl_enabled:
        return "sdl"
    return "native"
