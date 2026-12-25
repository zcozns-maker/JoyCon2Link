"""Which HID devices the watcher may open.

ViGEmBus publishes the virtual Xbox 360 pad as HID 045e:028e ("Xbox 360
Controller for Windows") and a virtual DualShock 4 as 054c:05c4. Opening
those and turning each into another ViGEm pad multiplies devices forever.
Virtual pads are recognized by the device instance path (ViGEmBus, ROOT,
or the XInput `&IG_` node), never by Sony's VID alone. Every Microsoft
045e device is refused as well: that is both real Xbox hardware and the
spoofed ViGEm Xbox pad.
"""

from __future__ import annotations

MAX_HID_DEVICES = 8

MICROSOFT_VID = 0x045E

# Instance-id fragment for the Bluetooth HID service. A BT pad Windows has no
# vendor entry for reports VID/PID 0000 and puts this in its path.
BLUETOOTH_HID_SERVICE = "{00001124-0000-1000-8000-00805f9b34fb}"

# Sony pads. 05c4 is also what a ViGEm DS4 claims, so the path check still applies.
SONY_VID = 0x054C
DS4_PIDS = {0x05C4, 0x09CC, 0x0BA0}
DUALSENSE_PIDS = {0x0CE6, 0x0DF2}

# Classic Switch HID. Switch 2 Pro and the NSO GameCube adapter are BLE
# product ids (0x2069, 0x2073), not confirmed USB HID product ids. Add those
# in [hid] allow if a capture shows a stable PID.
NINTENDO_VID = 0x057E
NINTENDO_PIDS = {
    0x2006,  # Joy-Con (L)
    0x2007,  # Joy-Con (R)
    0x2009,  # Pro Controller
    0x200E,  # Joy-Con charging grip
}

# Vendors whose USB ids are gamepads, including Switch mode.
# PowerA 20d6 and the older 24c6, HORI 0f0d, PDP 0e6f, 8BitDo 2dc8.
THIRD_PARTY_VIDS = {0x20D6, 0x24C6, 0x0F0D, 0x0E6F, 0x2DC8}


def parse_vidpid(text: str) -> tuple[int, int] | None:
    cleaned = text.strip().lower().replace("usb:", "")
    if ":" not in cleaned:
        return None
    vid_s, pid_s = cleaned.split(":", 1)
    try:
        return int(vid_s, 16), int(pid_s, 16)
    except ValueError:
        return None


def _instance_from_path(path: str) -> str:
    """`\\\\?\\HID#VID_054C&PID_05C4&REV_0100#2&3cfa6a1&1&0000#{guid}` -> device instance id."""

    body = path.replace("/", "\\")
    body = body.lstrip("\\")
    if body.startswith("?\\"):
        body = body[2:]
    parts = body.split("#")
    if len(parts) < 3:
        return ""
    return "\\".join(parts[:3])


_vigem_cache: dict[str, bool] = {}


def _ancestor_is_vigem(instance: str) -> bool:
    """Walk the PnP parent chain and report whether a ViGEmBus device drives it.

    Measured on the person's machine: the virtual DualShock 4 that ViGEmBus
    exports has the instance id
    HID\\VID_054C&PID_05C4&REV_0100\\2&3cfa6a1&1&0000 - what a real pad looks
    like, so no marker in the path itself gives it away. Its ancestor chain is
    HID -> USB\\VID_054C&PID_05C4&REV_0100 -> ROOT\\SYSTEM\\0001, and that
    last node's service is ViGEmBus. Reading the path was never enough.
    """

    if not instance:
        return False
    cached = _vigem_cache.get(instance)
    if cached is not None:
        return cached
    result = False
    try:
        import ctypes
        from ctypes import wintypes

        cm = ctypes.WinDLL("cfgmgr32")
        cm.CM_Locate_DevNodeW.restype = wintypes.ULONG
        cm.CM_Locate_DevNodeW.argtypes = [
            ctypes.POINTER(wintypes.ULONG), wintypes.LPCWSTR, wintypes.ULONG]
        cm.CM_Get_Parent.restype = wintypes.ULONG
        cm.CM_Get_Parent.argtypes = [
            ctypes.POINTER(wintypes.ULONG), wintypes.ULONG, wintypes.ULONG]
        cm.CM_Get_DevNode_Registry_PropertyW.restype = wintypes.ULONG
        cm.CM_Get_DevNode_Registry_PropertyW.argtypes = [
            wintypes.ULONG, wintypes.ULONG, ctypes.POINTER(wintypes.ULONG),
            wintypes.LPVOID, ctypes.POINTER(wintypes.ULONG), wintypes.ULONG]
        node = wintypes.ULONG(0)
        if cm.CM_Locate_DevNodeW(ctypes.byref(node), instance, 0) != 0:
            result = False
        else:
            for _ in range(8):
                # CM_DRP_SERVICE (0x05) names the driver: ViGEmBus on the bus node.
                buf = ctypes.create_unicode_buffer(256)
                size = wintypes.ULONG(512)
                rc = cm.CM_Get_DevNode_Registry_PropertyW(
                    node, 0x05, None, ctypes.byref(buf), ctypes.byref(size), 0)
                if rc == 0 and "vigem" in buf.value.lower():
                    result = True
                    break
                parent = wintypes.ULONG(0)
                if cm.CM_Get_Parent(ctypes.byref(parent), node, 0) != 0:
                    break
                node = parent
    except Exception:
        result = False
    if result:
        _vigem_cache[instance] = True
    return result


def is_virtual_instance(path: str) -> bool:
    """True when this HID node is a virtual bus device, not a physical pad.

    Two checks, because the second one is the one that actually fires for the
    virtual DualShock 4: a marker in the path (XInput `&ig_`, ViGEmBus, ROOT),
    and then the PnP ancestry walk, since ViGEm's DS4 instance id looks like a
    physical pad's.
    """

    text = path.replace("/", "\\").lower()
    markers = ("vigem", "nefarius", "root\\", "root#", "&ig_", "\\ig_")
    if any(marker in text for marker in markers):
        return True
    return _ancestor_is_vigem(_instance_from_path(path))


def admit_hid(
    vendor: int,
    product: int,
    path: str,
    *,
    extra: tuple[tuple[int, int], ...] = (),
    already_open: int = 0,
) -> tuple[bool, str]:
    """Return (allowed, reason). Reason is empty when allowed."""

    if vendor == MICROSOFT_VID:
        return False, "Microsoft 045e (Xbox and ViGEm's spoofed Xbox pad)"
    if is_virtual_instance(path):
        return False, "virtual instance path (ViGEm / ROOT / XInput IG)"
    if already_open >= MAX_HID_DEVICES:
        return False, f"hard cap of {MAX_HID_DEVICES} HID pads"
    if (vendor, product) in extra:
        return True, ""
    if vendor == SONY_VID and product in DS4_PIDS | DUALSENSE_PIDS:
        return True, ""
    if vendor == NINTENDO_VID and product in NINTENDO_PIDS:
        return True, ""
    if vendor in THIRD_PARTY_VIDS:
        return True, ""
    # A Bluetooth HID pad that Windows has no vendor entry for enumerates as
    # 0000:0000 over the Bluetooth HID service, whatever the real maker. PDP and
    # several other third-party pads land here, and refusing the null id dropped
    # them entirely - the pad paired in Windows and then never appeared in UCL.
    # The virtual-pad and Microsoft checks above already ran, so this cannot
    # re-open a ViGEm device, and the caller has already filtered to gamepad
    # usage collections.
    if vendor == 0 and product == 0 and BLUETOOTH_HID_SERVICE in path.lower():
        return True, ""
    return False, "not on the HID allow list"


def blocked_output_identity(key: str) -> bool:
    """True if this ViGEm device key is itself a pad we must not re-create."""

    text = key.strip().lower()
    if text.startswith("045e:") or ":045e:" in text:
        return True
    return is_virtual_instance(text)
