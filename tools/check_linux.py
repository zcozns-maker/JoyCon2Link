"""Read-only Linux or Steam Deck capability checks. No device opens or driver changes."""
from ctypes.util import find_library
from importlib.util import find_spec
import json
import os
from pathlib import Path
import sys


def diagnose(platform, exists, writable, installed, library):
    if not platform.startswith("linux"):
        return {"platform": "other", "message": "Run on the Linux machine or Steam Deck."}
    return {
        "platform": "linux",
        "bluetooth_adapter_visible": exists("/sys/class/bluetooth", True),
        "system_bus_socket": exists("/run/dbus/system_bus_socket", False),
        "uinput_present": exists("/dev/uinput", False),
        "uinput_writable": writable("/dev/uinput"),
        "bleak": installed("bleak"),
        "evdev": installed("evdev"),
        "qt": installed("PySide6"),
        "sdl3_library_visible": library("SDL3"),
        "flatpak_environment": exists("/.flatpak-info", False),
    }


def exists(name, adapters):
    try:
        return any(Path(name).glob("hci*")) if adapters else Path(name).exists()
    except OSError:
        return False


def main():
    result = diagnose(sys.platform, exists, lambda p: os.access(p, os.W_OK),
                      lambda name: find_spec(name) is not None, lambda name: bool(find_library(name)))
    print(json.dumps(result, indent=2))
    if result["platform"] == "linux":
        print("Visibility only. Verify Bluetooth, virtual input and access in the app.")
        if not result["uinput_writable"]:
            print("Virtual output needs uinput access. Check distribution input permissions.")
        if result["flatpak_environment"]:
            print("These results apply inside this sandbox.")


if __name__ == "__main__":
    main()
