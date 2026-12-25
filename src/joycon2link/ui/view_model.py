"""Which drawing a pad uses, and how a snapshot becomes highlights.

No Qt here. The window paints from these values. Sideways is not a drawing:
a Joy-Con still looks like a Joy-Con, and the grip mode stays a separate control.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

JOYCON2_L = "joycon2-l"
JOYCON2_R = "joycon2-r"
JOYCON1_L = "joycon1-l"
JOYCON1_R = "joycon1-r"
PRO = "pro"
DS4 = "ds4"
DUALSENSE = "dualsense"
GENERIC = "generic"

DS4_PIDS = {0x05C4, 0x09CC, 0x0BA0}
DUALSENSE_PIDS = {0x0CE6, 0x0DF2}
JOYCON1_PIDS = {0x2006, 0x2007}

Quat = tuple[float, float, float, float]
Vec3 = tuple[float, float, float]
IDENTITY: Quat = (1.0, 0.0, 0.0, 0.0)


def drawing_kind(info: dict) -> str:
    """Pick the silhouette from the detected device, not from the saved mode."""

    model = str(info.get("model") or "")
    source = str(info.get("source") or "")
    kind = str(info.get("kind") or "")
    product = int(info.get("product") or 0)
    # Product IDs are vendor-local. Older snapshots can omit the vendor.
    sony = int(info.get("vendor") or 0) in (0, 0x054c)
    if sony and product in DUALSENSE_PIDS:
        return DUALSENSE
    if kind == "ds4" or (sony and product in DS4_PIDS):
        return DS4
    if model in {"left", "right"}:
        joycon1 = source == "hid" or product in JOYCON1_PIDS
        generation = "1" if joycon1 else "2"
        side = "l" if model == "left" else "r"
        return f"joycon{generation}-{side}"
    if model == "gamecube":
        return GENERIC
    if kind in {"pro", "generic"} or model == "pro":
        return PRO
    return GENERIC


@dataclass(frozen=True)
class StickView:
    x: float
    y: float
    in_deadzone: bool

    def offset(self, travel: float) -> tuple[float, float]:
        """Keep the drawn cap within its circular gate even on square input."""
        scale = travel / max(1., math.hypot(self.x, self.y))
        return self.x * scale, self.y * scale


@dataclass(frozen=True)
class ViewState:
    pressed: frozenset[str]
    left: StickView
    right: StickView
    trigger_l: float
    trigger_r: float
    touches: tuple[tuple[float, float], ...]
    deadzone: float
    lightbar: tuple[int, int, int]


def view_state(info: dict) -> ViewState:
    """Buttons light up, analog triggers fill, sticks keep a deadzone ring."""

    if "physical_buttons" in info:
        from joycon2link.protocol.report import Button
        pressed = frozenset(b.name for b in Button if int(b) & info["physical_buttons"])
    else:
        pressed = frozenset(str(name) for name in (info.get("buttons_down") or ()))
    deadzone = float(info.get("deadzone") if info.get("deadzone") is not None else 0.06)
    triggers = info.get("triggers") or (0.0, 0.0)

    # Physical reports may set a digital bit partway through an analog
    # pull. Keep the actual travel for both renderers. Digital-only pads
    # and legacy button lists still get the full press indication.
    def travel(index: int, key: str) -> float:
        value = max(0.0, _clamp(triggers[index])) if index < len(triggers) else 0.0
        if key in pressed and ("physical_buttons" not in info or value == 0.0):
            return 1.0
        return value

    touches = []
    for point in info.get("touches") or ():
        if not isinstance(point, (tuple, list)) or len(point) < 2:
            continue
        try:
            u, v = float(point[0]), float(point[1])
        except (TypeError, ValueError, OverflowError):
            continue
        if 0. <= u <= 1. and 0. <= v <= 1.:
            touches.append((u, v))
    bar = info.get("lightbar") or (70, 140, 255)
    return ViewState(
        pressed=pressed,
        left=_stick(info.get("left_stick"), deadzone),
        right=_stick(info.get("right_stick"), deadzone),
        trigger_l=travel(0, "ZL"),
        trigger_r=travel(1, "ZR"),
        touches=tuple(touches),
        deadzone=max(0.0, deadzone),
        lightbar=(int(bar[0]), int(bar[1]), int(bar[2])),
    )


def _stick(value, deadzone: float) -> StickView:
    pair = value or (0.0, 0.0)
    x = _clamp(pair[0], limit=1.0)
    y = _clamp(pair[1], limit=1.0)
    # Match mapped input at the exact boundary. A centered cap stays
    # neutral even when the deadzone is disabled.
    radius2 = x*x + y*y
    dead = max(0., deadzone)
    return StickView(x, y, radius2 == 0. or radius2 < dead*dead)


def _clamp(value, limit: float = 1.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(-limit, min(limit, number)) if math.isfinite(number) else 0.0


def qmul(left: Quat, right: Quat) -> Quat:
    lw, lx, ly, lz = left
    rw, rx, ry, rz = right
    return (
        lw * rw - lx * rx - ly * ry - lz * rz,
        lw * rx + lx * rw + ly * rz - lz * ry,
        lw * ry - lx * rz + ly * rw + lz * rx,
        lw * rz + lx * ry - ly * rx + lz * rw,
    )


def qnorm(quat: Quat) -> Quat:
    length = math.sqrt(sum(part * part for part in quat))
    if length < 1e-8:
        return IDENTITY
    return (quat[0] / length, quat[1] / length, quat[2] / length, quat[3] / length)


def rotate_vec(quat: Quat, vector: Vec3) -> Vec3:
    _w, x, y, z = quat
    vx, vy, vz = vector
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return (
        vx + quat[0] * tx + (y * tz - z * ty),
        vy + quat[0] * ty + (z * tx - x * tz),
        vz + quat[0] * tz + (x * ty - y * tx),
    )


def step_attitude(
    quat: Quat,
    gyro_dps: Vec3 | None,
    accel_g: Vec3 | None,
    dt: float,
    accel_blend: float = 0.02,
) -> Quat:
    """Integrate mapped gyro, then lean a little toward mapped gravity.

    `gyro_dps` is (pitch, yaw, roll) after the existing axis map. Accel is the
    same wire frame (flat is about (0, -1, 0)). A missing accel skips the
    correction so a test can check the gyro step on its own.
    """

    dt = max(0.0, min(0.05, float(dt)))
    if gyro_dps is None or not all(map(math.isfinite, gyro_dps)):
        gyro_dps = (0.0, 0.0, 0.0)
    pitch, yaw, roll = gyro_dps
    omega = qnorm((
        1.0,
        math.radians(pitch) * dt * 0.5,
        math.radians(yaw) * dt * 0.5,
        math.radians(roll) * dt * 0.5,
    ))
    fused = qnorm(qmul(quat, omega))
    if accel_g is None or accel_blend <= 0.0:
        return fused
    magnitude = math.sqrt(accel_g[0] ** 2 + accel_g[1] ** 2 + accel_g[2] ** 2)
    if not 0.5 <= magnitude <= 1.5:
        return fused
    measured = (accel_g[0] / magnitude, accel_g[1] / magnitude, accel_g[2] / magnitude)
    predicted = rotate_vec(fused, (0.0, -1.0, 0.0))
    correction = _scale_quat(_vec_quat(predicted, measured), accel_blend)
    return qnorm(qmul(correction, fused))


def _scale_quat(quat: Quat, amount: float) -> Quat:
    """A fraction of the rotation. amount 0 is identity, 1 is the full quat."""

    w = max(-1.0, min(1.0, quat[0]))
    angle = 2.0 * math.acos(w)
    if angle < 1e-6:
        return IDENTITY
    scale = math.sin(angle * amount * 0.5) / math.sin(angle * 0.5)
    half = math.cos(angle * amount * 0.5)
    return qnorm((half, quat[1] * scale, quat[2] * scale, quat[3] * scale))


def _vec_quat(src: Vec3, dst: Vec3) -> Quat:
    cross = (
        src[1] * dst[2] - src[2] * dst[1],
        src[2] * dst[0] - src[0] * dst[2],
        src[0] * dst[1] - src[1] * dst[0],
    )
    dot = max(-1.0, min(1.0, src[0] * dst[0] + src[1] * dst[1] + src[2] * dst[2]))
    # Opposite vectors have a zero cross product. Pick a perpendicular
    # axis before normalization would turn the zero quaternion into identity.
    if dot < 0.0 and math.hypot(*cross) < 1e-8:
        x, y, z = src
        return qnorm((0., -y, x, 0.) if abs(x) > abs(z) else (0., 0., -z, y))
    return qnorm((1.0 + dot, *cross))
