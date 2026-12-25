"""Optional SDL3 input for mapped pads outside the dedicated radio / raw HID path."""
from __future__ import annotations

import ctypes as c
from ctypes.util import find_library
from hashlib import sha256
import logging
import math
import ntpath
import os
from pathlib import Path
import sys
import time

from joycon2link.config import resource_root
from joycon2link.devices import remember_pad
from joycon2link.input.routes import owner
from joycon2link.pad_names import pad_label
from joycon2link.protocol.report import Button
from joycon2link.protocol.ids import Model
from joycon2link.protocol.motion import MotionSample

log = logging.getLogger(__name__)
FLAGS = 0x2000  # SDL_INIT_GAMEPAD
KEYS = (Button.A, Button.B, Button.X, Button.Y, Button.MINUS, Button.HOME, Button.PLUS,
        Button.STICK_L, Button.STICK_R, Button.L, Button.R, Button.UP, Button.DOWN,
        Button.LEFT, Button.RIGHT, Button.CAPTURE, Button.GR, Button.GL)


def eligible(cfg, vid, pid, path, name):
    return owner(cfg, vid, pid, path, name) == 'sdl'


def stick(x, y, dead):
    x, y = x / 32768., -y / 32768.
    return (0., 0.) if x*x + y*y < dead*dead else (x, y)


def decode(pressed, axes, dead):
    bits = 0
    for i, mask in enumerate(KEYS):
        if pressed[i]:
            bits |= int(mask)
    triggers = tuple(max(0., min(1., v / 32767.)) for v in axes[4:6])
    if triggers[0] > .35:
        bits |= int(Button.ZL)
    if triggers[1] > .35:
        bits |= int(Button.ZR)
    return bits, stick(*axes[:2], dead), stick(*axes[2:4], dead), triggers


def motion_sample(accel, gyro):
    if not all(math.isfinite(v) for v in (*accel, *gyro)):
        return None
    return MotionSample(accel_g=tuple(-v / 9.80665 for v in accel),
                        pitch_dps=math.degrees(gyro[0]), yaw_dps=math.degrees(gyro[1]),
                        roll_dps=math.degrees(gyro[2]))


def load_sdl():
    if sys.platform == "win32":
        # Use an installed runtime by absolute path, never search the current directory.
        candidates = [resource_root() / "native" / "SDL3.dll",
                      Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Steam" / "SDL3.dll"]
        path = next((p for p in candidates if p.is_absolute() and p.is_file()), None)
    else:
        path = find_library("SDL3")
    if not path:
        raise OSError("SDL3 runtime unavailable. Native inputs are still active.")
    api = c.CDLL(str(path))
    I, U, P, B, S = c.c_int, c.c_uint32, c.c_void_p, c.c_bool, c.c_char_p
    def bind(name, result, *args):
        fn = getattr(api, "SDL_" + name)
        fn.argtypes = args
        fn.restype = result
        setattr(api, name, fn)
    bind("PumpEvents", None)
    bind("GetVersion", I)
    if not 3002000 <= api.GetVersion() < 4000000:
        raise OSError("Requires SDL 3.2 or later in the 3.x series")
    bind("SetHint", B, S, S)
    bind("InitSubSystem", B, U)
    bind("QuitSubSystem", None, U)
    bind("UpdateGamepads", None)
    bind("SetGamepadEventsEnabled", None, B)
    bind("SetJoystickEventsEnabled", None, B)
    bind("GetGamepads", c.POINTER(U), c.POINTER(I))
    bind("free", None, P)
    bind("GetGamepadNameForID", S, U)
    bind("GetGamepadPathForID", S, U)
    bind("GetGamepadVendorForID", c.c_uint16, U)
    bind("GetGamepadProductForID", c.c_uint16, U)
    bind("IsJoystickVirtual", B, U)
    bind("OpenGamepad", P, U)
    bind("CloseGamepad", None, P)
    bind("GetGamepadSerial", S, P)
    bind("GetGamepadSteamHandle", c.c_uint64, P)
    bind("GamepadConnected", B, P)
    bind("GetGamepadButton", B, P, I)
    bind("GetGamepadAxis", c.c_int16, P, I)
    bind("SetGamepadSensorEnabled", B, P, I, B)
    bind("GetGamepadSensorData", B, P, I, c.POINTER(c.c_float), I)
    bind("RumbleGamepad", B, P, c.c_uint16, c.c_uint16, U)
    bind("SetGamepadLED", B, P, c.c_uint8, c.c_uint8, c.c_uint8)
    return api


def ids(api):
    count = c.c_int()
    items = api.GetGamepads(c.byref(count))
    if not items:
        return None  # SDL returns a non-null, terminated array even for zero devices.
    try:
        return list(items[:count.value])
    finally:
        api.free(items)


def _endpoint(path):
    return ntpath.normcase(path) if sys.platform == "win32" else os.path.normcase(path)


class SDLReader:
    def __init__(self, hub):
        self.hub = hub
        self.pads = {}
        self.ignored_instances = {}
        self.steam_instances = {}
        self.api = None
        self.next_scan = 0.

    def open(self):
        api = load_sdl()
        api.SetHint(b"SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", b"1")
        api.SetHint(b"SDL_JOYSTICK_HIDAPI_STEAM", b"1")
        api.SetHint(b"SDL_JOYSTICK_HIDAPI_COMBINE_JOY_CONS", b"0")
        if not api.InitSubSystem(FLAGS):
            raise OSError("SDL gamepad initialization failed")
        self.api = api
        api.SetGamepadEventsEnabled(False)
        api.SetJoystickEventsEnabled(False)

    def drop(self, ident):
        pad, key, _, _, path, _, _ = self.pads.pop(ident)
        if key in self.hub.cfg.ignored_devices:
            self.ignored_instances[ident] = key, path
        self.api.CloseGamepad(pad)
        self.hub.detach(key, "SDL disconnected")

    def _steam_owned(self, ident, pad, path, key):
        if not self.api.GetGamepadSteamHandle(pad):
            return False
        self.steam_instances[_endpoint(path)] = ident, key
        return True

    def scan(self):
        api, cfg = self.api, self.hub.cfg
        devices = ids(api)
        if devices is None:
            # A failed scan does not establish that Steam released a pad.
            # pump still checks each open handle before input and feedback.
            return
        present = set(devices)
        # Only the instance that reported Steam ownership can confirm its
        # release. An alias with a lower ID may report a zero handle.
        self.steam_instances = {path: entry for path, entry in self.steam_instances.items()
                                if entry[0] in present}
        claimed = set()
        for i, (pad, key, vid, pid, path, name, _) in list(self.pads.items()):
            if (i not in present or key in cfg.ignored_devices or api.IsJoystickVirtual(i)
                    or not eligible(cfg, vid, pid, path, name)):
                self.drop(i)
            elif self._steam_owned(i, pad, path, key):
                # Keep aliases of this endpoint out of the same rescan.
                claimed.add(_endpoint(path))
                self.drop(i)
        # An ignored SDL instance can have aliases with different serials.
        # Keep its path reserved only while that instance is still present.
        for ident, (key, path) in list(self.ignored_instances.items()):
            if ident in present and key in cfg.ignored_devices:
                claimed.add(_endpoint(path))
            else:
                del self.ignored_instances[ident]
        # Preserve the existing reader when multiple backends report one endpoint.
        claimed.update(_endpoint(entry[4]) for entry in self.pads.values())
        for i in sorted(present):
            if i in self.pads or api.IsJoystickVirtual(i) or len(self.pads) >= 8:
                continue
            path = (api.GetGamepadPathForID(i) or b"").decode(errors="replace")
            endpoint = _endpoint(path)
            reserved = self.steam_instances.get(endpoint)
            if not path or endpoint in claimed or (reserved and reserved[0] != i):
                continue
            name = (api.GetGamepadNameForID(i) or b"Gamepad").decode(errors="replace")
            vid, pid = api.GetGamepadVendorForID(i), api.GetGamepadProductForID(i)
            if not eligible(cfg, vid, pid, path, name):
                continue
            pad = api.OpenGamepad(i)
            if not pad:
                continue
            uid = api.GetGamepadSerial(pad) or path.lower().encode()
            key = f"sdl:{vid:04x}:{pid:04x}:" + sha256(uid).hexdigest()[:24]
            # Different SDL backends can expose one serial over different
            # paths. A later Steam alias also invalidates an earlier reader.
            if self._steam_owned(i, pad, path, key):
                claimed.add(endpoint)
                api.CloseGamepad(pad)
                for other, entry in list(self.pads.items()):
                    if entry[1] == key:
                        self.drop(other)
                continue
            self.steam_instances.pop(endpoint, None)
            if any(owner_key == key for _, owner_key in self.steam_instances.values()):
                api.CloseGamepad(pad)
                continue
            if key in cfg.ignored_devices:
                self.ignored_instances[i] = key, path
                claimed.add(endpoint)
                api.CloseGamepad(pad)
                continue
            if any(x[1] == key for x in self.pads.values()):
                api.CloseGamepad(pad)
                continue
            imu = all(api.SetGamepadSensorEnabled(pad, sensor, True) for sensor in (1, 2))
            self.pads[i] = pad, key, vid, pid, path, name, imu
            claimed.add(endpoint)
            remember_pad(self.hub, key, pad_label(name, vid, pid))
        self.hub.sdl_status = f"SDL3 ready • {len(self.pads)} additional pads. Raw HID and Xbox stay on their own paths."

    def _can_poll(self, ident, pad, key, path):
        return (key not in self.hub.cfg.ignored_devices and self.api.GamepadConnected(pad)
                and not self._steam_owned(ident, pad, path, key))

    def pump(self):
        if not self.api:
            self.open()
        api = self.api
        api.PumpEvents()
        api.UpdateGamepads()
        now = time.perf_counter()
        if now >= self.next_scan:
            self.next_scan = now + 1.
            self.scan()
        for i, (pad, key, vid, pid, path, name, imu) in list(self.pads.items()):
            if not self._can_poll(i, pad, key, path):
                self.drop(i)
                continue
            bits, left, right, triggers = decode(
                [api.GetGamepadButton(pad, j) for j in range(len(KEYS))],
                [api.GetGamepadAxis(pad, j) for j in range(6)], self.hub.cfg.stick_deadzone)
            sample = None
            if imu:
                a, g = (c.c_float * 3)(), (c.c_float * 3)()
                if api.GetGamepadSensorData(pad, 1, a, 3) and api.GetGamepadSensorData(pad, 2, g, 3):
                    sample = motion_sample(a, g)
            # Ownership can change while polling axes and sensors. Discard
            # the partial frame before it reaches any output or tap queue.
            if not self._can_poll(i, pad, key, path):
                self.drop(i)
                continue
            self.hub.on_hid_sample(key, model=Model.PRO, kind="generic", buttons=bits,
                left=left, right=right, motion=sample, battery_mv=None, path=path,
                host_time=now, triggers=triggers, vendor=vid, product=pid, product_name=name,
                motion_available=sample is not None)
            feedback = self.hub.drain_feedback(key)
            for kind, value in feedback:
                if not self._can_poll(i, pad, key, path):
                    self.drop(i)
                    break
                if kind == "rumble" and isinstance(value, int):
                    intensity = min(255, max(0, value)) * 257
                    api.RumbleGamepad(pad, intensity, intensity, 120)
                elif kind == "led" and isinstance(value, int):
                    api.SetGamepadLED(pad, 0, 100 if value else 0, 210 if value else 0)

    def close(self):
        if self.api:
            for i in list(self.pads):
                self.drop(i)
            self.ignored_instances.clear()
            self.steam_instances.clear()
            self.api.QuitSubSystem(FLAGS)
            self.api = None


def attach_sdl(window):
    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtWidgets import QApplication
    reader = SDLReader(window.hub)
    timer = QTimer(window)
    timer.setTimerType(Qt.PreciseTimer)
    def update():
        if not window.hub.cfg.sdl_enabled:
            reader.close()
            window.hub.sdl_status = ""
            if timer.interval() != 500:
                timer.setInterval(500)
            return
        try:
            reader.pump()
            if timer.interval() != 4:
                timer.setInterval(4)
        except Exception as exc:
            reader.close()
            window.hub.sdl_status = f"SDL3 unavailable • {exc}"
            log.warning("SDL3 input disabled: %s", exc)
            timer.setInterval(10000)
    timer.timeout.connect(update)
    timer.start(500)
    QApplication.instance().aboutToQuit.connect(reader.close)
