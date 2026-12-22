"""Single owner for each exposed gamepad interface. No radio changes."""
from joycon2link.input.hid_allow import admit_hid, is_virtual_instance


def owner(cfg, vid, pid, path, name=""):
    if not path or not vid or not pid:
        return "unknown"
    if vid == 0x045e or "&ig_" in path.lower():
        return "native"
    if is_virtual_instance(path) or any(tag in (name + " " + path).lower() for tag in
                                       ("virtual", "vigem", "joycon2link", "ucl gamepad", "uinput", "vxbox")):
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
