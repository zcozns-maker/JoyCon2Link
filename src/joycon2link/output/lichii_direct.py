"""Send physical Joy-Con reports to Lichii's local Direct receiver.

Lichii answers on the sender's own UDP port (no extra listening port here):

* J2LQ v1, 6 bytes: which hands Lichii wants optical-mouse data for.
* J2LR v1, 28 bytes: rumble for one hand (Grip Preview 10). See
  parse_rumble(). Older JoyCon2Link builds drop it because they only accept
  the 6-byte J2LQ shape; Lichii never needs an answer to it.
"""

from __future__ import annotations

import math
import socket
import struct
import time
from dataclasses import dataclass

from joycon2link.protocol.ids import ACCEL_LSB_PER_G, GYRO_DPS_PER_LSB


_PACKET = struct.Struct("<4sBBBBQI8f")
_MULTI = struct.Struct("<4sBBBBQI9f")
_OPTICAL_PACKET = struct.Struct("<4sBBBBHH")
# magic, version, side, sequence, time-to-live ms, reserved,
# low amplitude, low frequency Hz, high amplitude, high frequency Hz.
RUMBLE_PACKET = struct.Struct("<4sBBHHH4f")
RUMBLE_MAGIC = b"J2LR"
RUMBLE_VERSION = 1
RUMBLE_TTL_MIN_MS = 20
RUMBLE_TTL_MAX_MS = 1000
_ENDPOINT = ("127.0.0.1", 26771)
TARGETS = {"Lichii": _ENDPOINT, "Eden": ("127.0.0.1",26774), "Eglantine": ("127.0.0.1",26775)}
_ZERO = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class RumbleCommand:
    side: int
    sequence: int
    ttl_s: float
    low_amp: float
    low_freq: float
    high_amp: float
    high_freq: float

    @property
    def silent(self) -> bool:
        return self.low_amp <= 0.0 and self.high_amp <= 0.0


def encode_rumble(side: int, sequence: int, low_amp: float, low_freq: float,
                  high_amp: float, high_freq: float, ttl_ms: int = 200) -> bytes:
    """The J2LR v1 datagram, as Lichii sends it. Used by tests and tools."""

    return RUMBLE_PACKET.pack(RUMBLE_MAGIC, RUMBLE_VERSION, side, sequence & 0xFFFF,
                              ttl_ms & 0xFFFF, 0, low_amp, low_freq, high_amp, high_freq)


def parse_rumble(data: bytes) -> RumbleCommand | None:
    """Validate one J2LR v1 datagram. Anything else (or a future version) is None.

    Amplitudes are 0..1 after Lichii's own per-player strength. Frequencies are
    Hz and only carried for a future HD encoder. The motor must stop by itself
    once ttl_s passes without another packet for that hand.
    """

    if len(data) != RUMBLE_PACKET.size or data[:4] != RUMBLE_MAGIC or data[4] != RUMBLE_VERSION:
        return None
    _, _, side, sequence, ttl_ms, _reserved, low_amp, low_freq, high_amp, high_freq = RUMBLE_PACKET.unpack(data)
    if side > 1:
        return None
    values = (low_amp, low_freq, high_amp, high_freq)
    if not all(math.isfinite(v) for v in values):
        return None
    if not (-0.001 <= low_amp <= 1.001 and -0.001 <= high_amp <= 1.001):
        return None
    if not (0.0 <= low_freq <= 4000.0 and 0.0 <= high_freq <= 4000.0):
        return None
    ttl_ms = max(RUMBLE_TTL_MIN_MS, min(RUMBLE_TTL_MAX_MS, ttl_ms or 200))
    return RumbleCommand(side, sequence, ttl_ms / 1000.0, max(0.0, min(1.0, low_amp)), low_freq,
                         max(0.0, min(1.0, high_amp)), high_freq)


def sequence_newer(sequence: int, last: int | None) -> bool:
    """16-bit wrap-around compare; a reordered or replayed packet is dropped."""

    if last is None:
        return True
    delta = (sequence - last) & 0xFFFF
    return 0 < delta < 0x8000


def _imu(motion):
    rates = tuple(v/360.0 for v in (motion.pitch_dps, motion.yaw_dps, motion.roll_dps))
    return rates, tuple(-v for v in motion.accel_g)


class LichiiDirect:
    def __init__(self, target="Lichii") -> None:
        self.target = target
        self.endpoint = TARGETS[target]
        self.last_ack = None
        self.multi_until = 0.0
        self._next_probe = 0.0
        self.slots = {}  # Session reservations survive a physical disconnect.
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.setblocking(False)
        self._mask = 0
        self._expires = 0.0
        self._next_poll = 0.0
        self._rumble: list[RumbleCommand] = []
        self._rumble_seq: dict[int, int] = {}
        self._rumble_last_accepted: dict[int, float] = {}
        self.closed = False

    def close(self) -> None:
        """Stop Direct output. Lichii's own 250 ms timeout makes both hands neutral."""

        if self.closed:
            return
        for side in (0, 1):
            self.send(side, connected=False)
        for slot in self.slots.values():
            self.release_slot(slot)
        self.closed = True
        try:
            self._socket.close()
        except OSError:
            pass

    def poll(self, force: bool = False) -> None:
        """Drain Lichii's answers: the optical request mask and rumble packets."""

        now = time.monotonic()
        if self.closed or (not force and now < self._next_poll):
            return
        self._next_poll = now + 0.003
        if (self.target == "Eglantine" and self.slots and now >= self.multi_until
                and now >= self._next_probe):
            self._next_probe = now + 0.25
            self._send(b"UCL-4P/?")
        for _ in range(32):
            try:
                data, sender = self._socket.recvfrom(64)
            except OSError:
                break
            if sender != self.endpoint:
                continue
            if self.target != "Lichii":
                if data == b"UCL-OK/1":
                    self.last_ack = now
                elif data == b"UCL-4P/2" and self.target == "Eglantine":
                    self.multi_until = now + 0.8
                if self.target != "Eglantine" or now >= self.multi_until or data[:4] != RUMBLE_MAGIC:
                    continue
            if len(data) == 6 and data[:5] == b"J2LQ\x01" and data[5] <= 3:
                self._mask, self._expires = data[5], now + 0.25
                continue
            command = parse_rumble(data)
            if command is None:
                continue
            # Lichii restarts its counters on launch. Once every possible
            # command for this hand has expired, allow a new sequence origin.
            # Rejected packets must never prolong the old session.
            last = self._rumble_last_accepted.get(command.side)
            if last is not None and now - last < RUMBLE_TTL_MAX_MS / 1000:
                if not sequence_newer(command.sequence, self._rumble_seq[command.side]):
                    continue
            self._rumble_last_accepted[command.side] = now
            self._rumble_seq[command.side] = command.sequence
            self._rumble.append(command)
            del self._rumble[:-8]

    def take_rumble(self) -> list[RumbleCommand]:
        """Rumble packets received since the last call, oldest first."""

        self.poll()
        taken, self._rumble = self._rumble, []
        return taken

    def requested(self, side: int) -> bool:
        self.poll()
        now = time.monotonic()
        return now < self._expires and bool(self._mask & (1 << side))

    def send(
        self,
        side: int,
        buttons: int = 0,
        stick: tuple[float, float] = (0.0, 0.0),
        accel: tuple[int, int, int] | None = None,
        gyro: tuple[int, int, int] | None = None,
        *,
        connected: bool = True,
        physical_motion=None,
        slot=0,
    ) -> None:
        if slot and (slot not in (1, 2, 3) or self.target != "Eglantine"
                     or time.monotonic() >= self.multi_until):
            return
        flags = int(connected)
        rates = gravity = _ZERO
        if connected and physical_motion is not None:
            flags |= 2
            rates,gravity = _imu(physical_motion)
        elif connected and accel is not None and gyro is not None:
            flags |= 2
            # Match the body basis implied by the hardware-checked default
            # DSU axis mapping and Lichii's DSU receiver. Use physical units.
            rates = tuple(value * GYRO_DPS_PER_LSB / 360.0 for value in gyro)
            gravity = tuple(-value / ACCEL_LSB_PER_G for value in accel)
        values = (
            b"J2LK", 2 if slot else 1, side, flags, slot, time.monotonic_ns() // 1000, buttons,
            stick[0], -stick[1], *rates, *gravity,
        )
        self._send(_MULTI.pack(*values, 0.) if slot else _PACKET.pack(*values))

    def release_slot(self, slot):
        for side in (0, 1):
            self._send(_MULTI.pack(b"J2LK", 2, side, 0, slot,
                                   time.monotonic_ns() // 1000, 0, *([0.] * 9)))

    def send_pad(self, buttons, left, right, triggers, motion, *, slot=0):
        if slot and (slot not in (1, 2, 3) or self.target != "Eglantine"
                     or time.monotonic() >= self.multi_until):
            return
        from joycon2link.protocol.report import Button
        if triggers[0] >= .5:
            buttons |= int(Button.ZL)
        if triggers[1] >= .5:
            buttons |= int(Button.ZR)
        stamp = time.monotonic_ns() // 1000
        rates = gravity = _ZERO
        if motion is not None:
            rates,gravity = _imu(motion)
        # Receiver selects the hand-specific bits. Never invent a second gyro.
        for side,stick in enumerate((left,right)):
            imu = side == 1 and motion is not None
            values = (b"J2LK", 2 if slot else 1, side, 3 if imu else 1, slot, stamp,
                      int(buttons), stick[0], -stick[1], *(rates if imu else _ZERO),
                      *(gravity if imu else _ZERO))
            if slot:
                self._send(_MULTI.pack(*values, max(0., min(1., triggers[side]))))
            else:
                self._send(_PACKET.pack(*values))

    def send_optical(self, side: int, x: int, y: int, *, on_surface: bool) -> None:
        self._send(_OPTICAL_PACKET.pack(b"J2LM", 1, side, int(on_surface), 0, x, y))

    def _send(self, packet: bytes) -> None:
        if self.closed:
            return
        try:
            self._socket.sendto(packet, self.endpoint)
        except OSError:
            # Discard transient UDP errors so Direct never interrupts input.
            pass
