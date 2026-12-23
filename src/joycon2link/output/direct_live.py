"""Lichii Direct on and off without restarting JoyCon2Link (Grip Preview 10).

The output loop used to read "is Direct on?" once at start-up to decide the
Xbox pad gate, the Steam watch, the focus hand-off and the layout feedback
port. DirectRouter re-plans those whenever Direct output or the related
settings change, so the setup wizard and Settings take effect live.
"""

from __future__ import annotations

import logging

from joycon2link.output.focus import handoff_active
from joycon2link.output.steam_watch import virtual_pad_allowed

log = logging.getLogger(__name__)


class DirectRouter:
    def __init__(self, hub, *, steam_factory, focus_factory) -> None:
        self.hub = hub
        self._steam_factory = steam_factory
        self._focus_factory = focus_factory
        self.steam = None
        self.focus = None
        self.signature: tuple | None = None
        self.direct_active = False
        self.pad_mode = "auto"
        self._pad_gate: bool | None = None

    def signature_now(self) -> tuple[bool, str, bool]:
        cfg = self.hub.cfg
        if self.hub.direct is not None and (getattr(self.hub.direct,"target","Lichii") in ("Eden","Eglantine")
                                             or getattr(self.hub,"direct_source","")):
            return (True, "off", False)
        return (self.hub.direct is not None, str(cfg.virtual_with_direct), bool(cfg.focus_handoff))

    def steam_running(self) -> bool:
        return bool(self.steam is not None and self.steam.running)

    def refresh(self) -> bool:
        """Re-plan if Direct or its settings changed. True when something changed."""

        signature = self.signature_now()
        if signature == self.signature:
            return False
        first = self.signature is None
        self.signature = signature
        direct_active, pad_mode, handoff = signature
        self.direct_active, self.pad_mode = direct_active, pad_mode
        wants_focus = handoff_active(handoff, direct_active)
        if direct_active and (pad_mode == "auto" or wants_focus) and self.steam is None:
            # Kept once started: it is a 3 s process probe, and turning Direct
            # back on should not wait for the first probe.
            self.steam = self._steam_factory()
        if wants_focus and self.focus is None:
            self.focus = self._focus_factory(self.steam_running)
            log.info("focus hand-off: on. Lichii in front gets Lichii Direct, other windows get the Xbox pad; "
                     "Home taps Guide for the Steam overlay, Capture+Home is HOME in Lichii")
        elif not wants_focus and self.focus is not None:
            self.focus = None
            log.info("focus hand-off: off")
        self.hub.focus = self.focus
        self._pad_gate = None
        if not first:
            log.info("Lichii Direct %s (applied live): Xbox pad %s, hand-off %s",
                     "on" if direct_active else "off", pad_mode, "on" if self.focus is not None else "off")
        return True

    def pads_allowed(self) -> bool:
        if self.focus is not None and self.pad_mode != "off":
            # The hand-off already keeps the pad idle while Lichii is in front.
            if self._pad_gate is not True:
                self._pad_gate = True
                log.info("virtual Xbox pad: on (focus hand-off routes input by window)")
            return True
        allowed = virtual_pad_allowed(self.direct_active, self.pad_mode, self.steam_running())
        if allowed != self._pad_gate:
            self._pad_gate = allowed
            if not self.direct_active:
                log.info("virtual Xbox pad: on")
            elif allowed:
                log.info("virtual Xbox pad: on (%s). In Lichii bind player 1 to Lichii Direct, not the Xbox pad, "
                         "to avoid double input", "Steam is running" if self.pad_mode == "auto" else "always")
            else:
                log.info("virtual Xbox pad: off while Lichii Direct is on (%s)",
                         "Steam is not running" if self.pad_mode == "auto" else "set to never")
        return allowed

    def close(self) -> None:
        if self.steam is not None:
            self.steam.stop()
            self.steam = None
        self.focus = None
        self.hub.focus = None
