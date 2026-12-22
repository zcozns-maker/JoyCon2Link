"""Rate-independent, clutch-activated relative aiming. One desktop cursor."""
from dataclasses import dataclass
import math

from joycon2link.protocol.report import Button


@dataclass(frozen=True)
class AimSettings:
    hold: Button = Button.ZL
    center: Button = Button.STICK_R
    horizontal: float = 14.0
    vertical: float = 14.0
    smoothing_ms: float = 14.0
    deadzone: float = 0.8
    invert_y: bool = False
    target: str = "mouse"


class GyroAim:
    def __init__(self, settings: AimSettings):
        self.settings = settings
        self.previous = None
        self.centered = False
        self.stick = None
        self.velocity = [0., 0.]
        self.fraction = [0., 0.]

    def update(self, t, motion, bits, sink):
        s = self.settings
        holding = bool(bits & s.hold)
        center = holding and bool(bits & s.center)
        self.stick = None
        if center and not self.centered and s.target == "mouse":
            sink.center()
        self.centered = center
        dt = 0 if self.previous is None else t - self.previous
        self.previous = t if holding and not center else None
        if not holding or center or not 0 < dt <= .075:
            self.velocity = [0., 0.]
            self.fraction = [0., 0.]
            return
        weight = 1.0 if not s.smoothing_ms else -math.expm1(-1000 * dt / s.smoothing_ms)
        delta = []
        for i, (rate, gain) in enumerate(((-motion.yaw_dps, s.horizontal),
                                            (motion.pitch_dps if s.invert_y else -motion.pitch_dps, s.vertical))):
            if not math.isfinite(rate):
                self.previous = None
                return
            speed = 0.0 if abs(rate) <= s.deadzone else rate * gain
            self.velocity[i] += weight * (speed - self.velocity[i])
            self.fraction[i] += self.velocity[i] * dt
            whole = math.trunc(self.fraction[i])
            self.fraction[i] -= whole
            delta.append(whole)
        if s.target == "stick":
            self.stick = tuple(max(-1., min(1., rate / 1800.)) for rate in self.velocity)
        elif any(delta):
            sink.move(*delta)
