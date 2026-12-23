"""Temporary output choices. Never write emulator files or change saved radio settings."""
from joycon2link.setup.discovery import identify


def detect(images, foreground, active):
    if images is None:
        return None
    apps = {identify(name) for _, name in images if name.lower().endswith(".exe")} - {None}
    front = identify(foreground or "")
    if front in apps:
        return front
    if active in apps:
        return active
    if len(apps) == 1:
        return next(iter(apps))
    return None if apps else ""


class Session:
    def __init__(self, hub):
        self.hub = hub
        self.active = ""
        self.previous = None
        self.candidate = None
        self.last = None
        self.original_target = "Lichii"
        self.last_target = None

    def update(self, target, preference="auto", *, stop=False):
        live = self.hub.direct is not None
        # Respect an explicit change made in Connection setup during this session.
        current = getattr(self.hub.direct,"target","Lichii") if live else None
        if self.last is not None and (self.last != live or current != self.last_target):
            self.previous = live
            self.last = None
            self.active = ""
            self.candidate = None
            return "Output changed manually. Automatic switching paused.", True
        if target is None and not stop:
            self.candidate = None
            return "Waiting for a clear emulator selection. Output unchanged.", False
        if stop:
            target = ""
        if not stop and target != self.active and self.candidate != target:
            self.candidate = target
            return "Checking emulator activity…", False
        self.candidate = None
        if not target:
            desired = self.previous
        elif preference == "keep":
            desired = self.previous if self.previous is not None else live
        else:
            desired = ((target == "Lichii" and preference != "universal") or
                       (target in ("Eden","Eglantine") and preference == "direct"))
        if desired is None:
            return "Waiting for an emulator.", False
        restoring = not target or preference == "keep"
        dest = (self.original_target if self.previous is not None else current) if restoring else target
        if desired != live or (desired and current != dest):
            if desired and dest != "Lichii":
                message = self.hub.set_direct_enabled(True, target=dest)
            else:
                message = self.hub.set_direct_enabled(desired)
            if (self.hub.direct is not None) != desired or (desired and getattr(self.hub.direct,"target","Lichii") != dest):
                return message, False
        if target:
            if self.previous is None:
                self.previous = live
                self.original_target = current or "Lichii"
            self.last_target = dest if desired else None
            self.active, self.last = target, desired
            route = f"{dest} Direct" if desired else "Manual / virtual output"
            if desired and dest in ("Eden","Eglantine"):
                import time
                ack = getattr(self.hub.direct,"last_ack",None)
                route += " / receiver confirmed" if ack and time.monotonic()-ack < 1 else " / waiting for receiver and input"
            if not desired and self.hub.cfg.virtual == "none":
                route = "Manual · virtual pads disabled"
            if not desired and target in ("Eden", "Eglantine"):
                route += " · DSU enabled" if self.hub.cfg.dsu_enable else " · DSU disabled"
            return f"{target} — {route}", False
        self.active, self.previous, self.last = "", None, None
        return "Previous output restored. Waiting for an emulator.", False
