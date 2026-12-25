"""Per-user profile selection and device history. No OS pairing keys."""
from pathlib import Path
import logging

from joycon2link.ble.address import guard_key, lookup_keys
from joycon2link.config import load_config, save_config
from joycon2link.protocol.ids import Model

log = logging.getLogger(__name__)


def windows_profile(local: Path, bundle: Path, defaults: Path, explicit=None):
    legacy = local / "Programs" / "JoyCon2Link" / "joycon2link.toml"
    if explicit and Path(explicit).resolve() != legacy.resolve():
        cfg = load_config(Path(explicit))
        cfg.config_path = Path(explicit)
        return cfg
    path = local / "JoyCon2Link" / "profile" / "joycon2link.toml"
    if path.exists():
        return load_config(path)
    # Import once. Do not merge legacy peers back after the user forgets them.
    candidates = [legacy, bundle / "joycon2link.toml", bundle / "_internal" / "joycon2link.toml",
                  defaults / "joycon2link.toml"]
    cfg = None
    for src in dict.fromkeys(candidates):
        if not src.is_file():
            continue
        previous = load_config(src)
        if cfg is None:
            cfg = previous
        else:
            for attr in ("remembered", "paired_hosts", "console_hosts", "speed_profiles", "known_pads"):
                entries = getattr(cfg, attr)
                for key, value in getattr(previous, attr).items():
                    entries.setdefault(key, value)
    if cfg is None:
        cfg = load_config(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    save_config(path, cfg)
    return cfg


def devices(hub):
    with hub._lock:
        entries = {}
        for addr, kind in hub.cfg.remembered.items():
            try:
                label = Model(kind).label
            except ValueError:
                continue
            entries[guard_key(addr)] = (addr, label, "Bluetooth", "Waiting for wake", False)
        for addr, name in hub.cfg.known_pads.items():
            entries[addr] = (addr, name, "SDL" if addr.startswith("sdl:") else "HID", "Offline", False)
        for addr, live in hub.controllers.items():
            key = addr if live.source == "hid" else guard_key(addr)
            if key not in entries:
                continue
            _, label, source, state, _ = entries[key]
            if live.connected:
                state = "Connected"
            elif live.idle_sleeping:
                state = "Sleeping"
            elif live.link_state:
                state = live.link_state
            entries[key] = (addr, label, source, state, live.connected)
        return list(entries.values())


def forget(hub, addr, transport):
    cfg = hub.cfg
    ble = transport == "Bluetooth"
    key = guard_key(addr) if ble else addr
    with hub._lock:
        cfg.ignored_devices.add(key)
        if ble:
            for mapping in (cfg.remembered, cfg.paired_hosts, cfg.console_hosts):
                for saved in tuple(mapping):
                    if guard_key(saved) == key:
                        del mapping[saved]
        else:
            cfg.known_pads.pop(key, None)
        hub.save_config_now()
    if ble and hub.on_link_release:
        hub.release_link(addr)
    hub.note("Removed from UCL. Operating system pairing was left intact.")


def saved_host(cfg, address):
    return next((cfg.paired_hosts[k] for k in lookup_keys(address) if k in cfg.paired_hosts), "")


def remember_pad(hub, address, label):
    previous = hub.cfg.known_pads.get(address)
    if address in hub.cfg.ignored_devices or previous == label:
        return
    if previous is not None and (not label or previous.lower() not in {
        "wireless controller", "wireless gamepad", "gamepad"
    }):
        return
    with hub._lock:
        hub.cfg.known_pads[address] = label or "Gamepad"
        try:
            hub.save_config_now()
        except (OSError, ValueError):
            log.exception("Could not save controller history")
