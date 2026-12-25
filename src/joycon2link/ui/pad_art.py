"""Shared front profiles and live controller display widgets."""

from __future__ import annotations

import time
from dataclasses import replace

from joycon2link.ui.view_model import (
    IDENTITY,
    drawing_kind,
    rotate_vec,
    step_attitude,
    view_state,
)

try:
    from PySide6.QtCore import QPointF, QRectF, QSize, Qt
    from PySide6.QtGui import QColor, QTransform, QPainter, QPainterPath, QPalette, QPen
    from PySide6.QtWidgets import QApplication, QSizePolicy, QWidget
except ImportError as exc:  # pragma: no cover
    raise ImportError("PySide6 is required for the controller drawings.") from exc


HOT = QColor("#58d2ff")

# Logical canvases. The widget is a uniform scale of these, never a stretch.
# Joy-Con 2 is 100×260 (1:2.6). A pro body is 310×200 (1.55:1).
_DESIGN = {
    "joycon2-l": (100, 260),
    "joycon2-r": (100, 260),
    "joycon1-l": (100, 220),
    "joycon1-r": (100, 220),
    "pro": (310, 200),
    "pro2": (310, 200),
    "xbox": (318, 200),
    "gamecube": (320, 252),
    "ds4": (320, 200),
    "dualsense": (330, 220),
    "generic": (300, 190),
}


def model_kind(info):
    """Use the specific model when identified, preserving the shared fallback."""
    if info.get("model") == "gamecube":
        return "gamecube"
    if info.get("vendor") == 0x045e and info.get("product") in (0x0b12, 0x0b13):
        return "xbox"
    if info.get("product") == 0x2069 and info.get("vendor") in (0, None, 0x057e):
        return "pro2"
    return drawing_kind(info)


def display_state(frame, address, kind):
    state = view_state(frame)
    # SDL names positions A south, B east, X west and Y north. The raw
    # Sony and Nintendo parsers use different codes. Remap only for drawing.
    if address.startswith("sdl:") and kind != "xbox":
        labels = {"X": "Y", "Y": "X"}
        if kind not in ("ds4", "dualsense"):
            labels.update(A="B", B="A")
        state = replace(state, pressed=frozenset(labels.get(k, k) for k in state.pressed))
    return state


def design_pixels(kind: str, sideways: bool, height: int | None = None) -> tuple[int, int]:
    """A size in pixels at the controller's own aspect, so nothing is squashed."""

    logical_w, logical_h = _DESIGN.get(kind, _DESIGN["generic"])
    if sideways and kind.startswith("joycon"):
        logical_w, logical_h = logical_h, logical_w
    if height is None:
        height = 220 if logical_h >= logical_w else 170
    width = max(1, int(round(height * logical_w / logical_h)))
    return width, height


class PadCanvas(QWidget):
    """One controller drawing. The widget size is the design aspect, so a
    maximized window cannot squash it into a bar."""

    def __init__(self, compact: bool = False) -> None:
        super().__init__()
        self.hub = None
        self.address = ""
        self.expanded = False
        self.depth = True
        self.orbit = (0., 0.)
        self._drag = None
        self._visual = {}
        self.compact = compact
        self.kind = "generic"
        self.sideways = False
        self.state = view_state({})
        self.quat = IDENTITY
        self._gyro = (0.0, 0.0, 0.0)
        self._accel = None
        self._last = None
        self.active = True
        self._apply_size()

    @property
    def design_ratio(self) -> float:
        width, height = _DESIGN.get(self.kind, _DESIGN["generic"])
        if self.sideways and self.kind.startswith("joycon"):
            width, height = height, width
        return width / height

    def _limits(self) -> tuple[tuple[int, int], tuple[int, int]]:
        """Smallest and largest the drawing may be, along its longer side."""

        ratio = self.design_ratio
        if ratio >= 1.0:
            small = design_pixels(self.kind, self.sideways, height=max(1, int(round(160 / ratio))))
            big = design_pixels(self.kind, self.sideways, height=max(1, int(round(340 / ratio))))
        else:
            small = design_pixels(self.kind, self.sideways, height=160)
            big = design_pixels(self.kind, self.sideways, height=260)
        if self.expanded:
            big = design_pixels(self.kind, self.sideways, height=1600)
        return small, big

    def _floor(self) -> tuple[int, int]:
        return self._limits()[0]

    def _apply_size(self) -> None:
        """The widget is always the drawing's own aspect, never a stretched box."""

        small, big = self._limits()
        self.setMinimumSize(*small)
        self.setMaximumSize(*big)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        slot = self.parentWidget()
        if isinstance(slot, PadSlot):
            slot.setMinimumSize(*small)
            slot.fit()
        else:
            self.resize(*design_pixels(self.kind, self.sideways))

    def sizeHint(self):  # noqa: N802
        return QSize(*design_pixels(self.kind, self.sideways))

    def minimumSizeHint(self):  # noqa: N802
        return QSize(*self._floor())

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return max(1, int(round(width / max(0.01, self.design_ratio))))

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def set_sample(self, info: dict) -> None:
        address = info.get("address", "")
        if address != self.address:
            self._drag = None
            self.orbit = (0., 0.)
            self.reset_attitude()
        self.address = address
        self._visual = {k:info[k] for k in ("deadzone", "lightbar") if k in info}
        previous = self.kind, self.sideways
        self.kind = model_kind(info)
        self.sideways = bool(info.get("mode") == "sideways" and str(info.get("model") or "") in {"left", "right"})
        self.state = display_state(info, self.address, self.kind)
        motion = info.get("motion") or {}
        self._gyro = (
            float(motion.get("pitch") or 0.0),
            float(motion.get("yaw") or 0.0),
            float(motion.get("roll") or 0.0),
        )
        accel = motion.get("accel")
        self._accel = tuple(float(part) for part in accel) if accel else None
        if previous != (self.kind, self.sideways):
            self._drag = None
            self._apply_size()
        if self.active:
            self.update()

    def set_active(self, active: bool) -> None:
        self.active = active
        self.setUpdatesEnabled(active)
        if not active:
            self._last = None

    def reset_attitude(self) -> None:
        self.quat = IDENTITY
        self._last = None
        if self.active:
            self.update()

    def tick(self, now: float | None = None) -> None:
        if not self.active:
            return
        previous = self.state, self.depth, self.quat
        if self.hub is not None and self.address:
            if not self.expanded:
                self.depth = self.hub.cfg.depth_view
            frame = self.hub.viewer_frame(self.address)
            self.state = display_state({**self._visual, **frame}, self.address, self.kind)
            motion = frame.get("motion") or {}
            self._gyro = tuple(float(motion.get(axis) or 0) for axis in ("pitch","yaw","roll"))
            self._accel = motion.get("accel")
        moment = time.monotonic() if now is None else now
        if self._last is not None and self.depth:
            self.quat = step_attitude(self.quat, self._gyro, self._accel, moment - self._last)
        self._last = moment
        if previous != (self.state, self.depth, self.quat):
            self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        logical_w, logical_h = _DESIGN.get(self.kind, _DESIGN["generic"])
        sideways = self.sideways and self.kind.startswith("joycon")
        if sideways:
            logical_w, logical_h = logical_h, logical_w
        scale = min(self.width() / logical_w, self.height() / logical_h)
        painter.translate(
            (self.width() - logical_w * scale) / 2,
            (self.height() - logical_h * scale) / 2,
        )
        painter.scale(scale, scale)
        if sideways:
            if self.kind.endswith("-l"):
                painter.translate(0, logical_h)
                painter.rotate(-90)
            else:
                painter.translate(logical_w, 0)
                painter.rotate(90)
            logical_w, logical_h = logical_h, logical_w
        rect = QRectF(0, 0, logical_w, logical_h)
        from .depth import Model
        try:
            light = QApplication.palette().color(QPalette.Window).lightness() > 128
            Model(painter, self.kind, rect, self.state, self.quat, self.depth, self.orbit, light).render()
        finally:
            painter.end()

    def mousePressEvent(self, event):
        if self.depth and event.button() == Qt.LeftButton:
            self._drag = event.position(), self.orbit

    def mouseMoveEvent(self, event):
        if self.depth and self._drag:
            start, (x, y) = self._drag
            delta = event.position() - start
            dx = delta.x() * 2 / max(1, self.width())
            dy = delta.y() * 2 / max(1, self.height())
            # Invert the canvas rotation so a drag follows the screen axes.
            if self.sideways and self.kind.startswith("joycon"):
                dx, dy = (-dy, dx) if self.kind.endswith("-l") else (dy, -dx)
            self.orbit = (max(-.66, min(.8, x + dx)),
                          max(-.47, min(.8, y - dy)))
            self.update()

    def mouseReleaseEvent(self, event):
        self._drag = None

    def mouseDoubleClickEvent(self, event):
        self.orbit = (0., 0.)
        self._drag = None
        self.reset_attitude()


class PadSlot(QWidget):
    """Holds a PadCanvas at its own aspect inside whatever room the card has.

    A card that gets short hands its pad less height, and the pad keeps its
    proportions all the way down; a card with room to spare never stretches
    the drawing past the size it was drawn at.
    """

    def __init__(self, canvas: "PadCanvas") -> None:
        super().__init__()
        self.canvas = canvas
        canvas.setParent(self)
        self.setMinimumSize(canvas.minimumSize())
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.fit()

    def fit(self) -> None:
        """Largest size at the drawing's aspect that fits, clamped to its limits."""

        box = self.rect()
        if box.width() <= 0 or box.height() <= 0:
            return
        small, big = self.canvas._limits()
        ratio = self.canvas.design_ratio
        # Round once per axis. Rebuilding width from a rounded height can
        # exceed the slot by a pixel, especially for sideways Joy-Cons.
        width = min(box.width(), big[0])
        height = min(box.height(), big[1])
        width, height = (
            max(small[0], min(width, round(height * ratio))),
            max(small[1], min(height, round(width / ratio))),
        )
        self.canvas.setGeometry(
            (self.width() - width) // 2,
            (self.height() - height) // 2,
            width,
            height,
        )

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.fit()

    def sizeHint(self):  # noqa: N802
        return self.canvas.sizeHint()

    def minimumSizeHint(self):  # noqa: N802
        return self.canvas.minimumSizeHint()


class MotionBox(QWidget):
    """Fixed-size orientation cube. It does not scale with the controller body."""

    def __init__(self) -> None:
        super().__init__()
        self.quat = IDENTITY
        self.setFixedSize(140, 140)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def sizeHint(self):  # noqa: N802
        return self.minimumSize()

    def minimumSizeHint(self):  # noqa: N802
        return self.minimumSize()

    def set_quat(self, quat) -> None:
        self.quat = quat
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        _paint_box(painter, QRectF(8, 8, 124, 124), self.quat, tall=True)
        painter.end()


def outline_for(kind):
    """Edge of the face plate in model coordinates, shared by both views."""
    width, height = _DESIGN.get(kind, _DESIGN["generic"])
    if kind.startswith("joycon"):
        path = QPainterPath(QPointF(93, 14))
        path.lineTo(64, 14)
        edge = 15 if kind.startswith("joycon2") else 7
        path.cubicTo(33, 14, edge, 32, edge, 70)
        path.lineTo(edge, height - 67)
        path.cubicTo(edge, height - 31, 32, height - 9, 62, height - 9)
        path.lineTo(93, height - 9)
        path.closeSubpath()
        if kind.endswith("-r"):
            return QTransform(-1, 0, 0, 1, width, 0).map(path)
        return path

    # Half profiles run from the centre of the bridge around the left grip.
    if kind == "ds4":
        curves = [(140, 18, 110, 18, 88, 18), (73, 7, 45, 5, 35, 21),
                  (17, 48, 4, 120, 5, 158), (5, 194, 39, 205, 57, 168),
                  (66, 151, 70, 137, 80, 124), (98, 139, 122, 140, 137, 127),
                  (144, 126, 151, 126, 160, 126)]
    elif kind == "dualsense":
        curves = [(132, 18, 100, 20, 78, 23), (50, 26, 36, 30, 25, 64),
                  (7, 111, 0, 163, 16, 193), (21, 205, 31, 207, 50, 207),
                  (68, 163, 70, 139, 96, 139), (111, 139, 142, 139, 165, 139)]
    elif kind == "gamecube":
        curves = [(129, 18, 105, 23, 81, 30), (47, 33, 19, 56, 15, 90),
                  (10, 131, 0, 200, 17, 230), (29, 250, 47, 247, 53, 222),
                  (58, 198, 53, 180, 70, 164), (89, 205, 155, 191, 150, 147),
                  (148, 131, 133, 117, 129, 111), (143, 109, 150, 108, 160, 108)]
    elif kind == "xbox":
        curves = [(127, 18, 105, 18, 73, 17), (45, 17, 33, 36, 28, 50),
                  (14, 84, 0, 141, 7, 172), (10, 182, 26, 195, 39, 195),
                  (74, 171, 78, 137, 107, 137), (130, 137, 142, 137, 159, 137)]
    elif kind == "pro":
        curves = [(117, 18, 92, 12, 70, 14), (43, 16, 29, 31, 21, 61),
                  (11, 99, 1, 147, 8, 172), (15, 193, 37, 197, 53, 179),
                  (72, 157, 75, 132, 97, 132), (115, 132, 135, 135, 155, 135)]
    elif kind == "pro2":
        curves = [(120, 18, 97, 16, 72, 19), (43, 22, 31, 37, 25, 59),
                  (17, 87, 3, 150, 10, 170), (19, 199, 45, 196, 59, 172),
                  (72, 150, 73, 138, 89, 138), (120, 138, 131, 138, 155, 138)]
    else:
        curves = [(123, 19, 103, 13, 78, 12), (47, 9, 27, 25, 19, 55),
                  (9, 89, 1, 145, 8, 169), (15, 197, 45, 194, 59, 172),
                  (76, 146, 79, 127, 101, 126), (114, 126, 136, 126, 155, 126)]
    half = QPainterPath(QPointF(width / 2, 18))
    for curve in curves:
        half.cubicTo(*curve)
    right = QTransform(-1, 0, 0, 1, width, 0).map(half)
    half.connectPath(right.toReversed())
    half.closeSubpath()
    return half


def control_anchors(kind):
    if kind.startswith("joycon"):
        left = kind.endswith("-l")
        h = _DESIGN[kind][1]
        outer = 52 if kind.startswith("joycon2") else 47
        x, rail = (outer, 88) if left else (100-outer, 12)
        a = {"stick": (x, h * (.266 if left else .533)),
             "cluster": (x, h * (.533 if left else .266)),
             "sl": (rail, h * (.32 if left else .68)),
             "sr": (rail, h * (.68 if left else .32))}
        if left:
            a.update(minus=(69, 31), capture=(62, h * .708))
        else:
            a.update(plus=(31, 31), home=(38, h * .708))
            if kind == "joycon2-r":
                a["chat"] = (38, h * .822)
        return a
    w = _DESIGN.get(kind, _DESIGN["generic"])[0]
    if kind == "gamecube":
        return dict(left_stick=(72, 86), right_stick=(208, 151), dpad=(112, 151),
                    face=(248, 86), plus=(160, 90))
    if kind == "xbox":
        return dict(left_stick=(78, 65), right_stick=(203, 112), dpad=(116, 112),
                    face=(241, 65), minus=(136, 65), plus=(182, 65),
                    capture=(159, 82), home=(159, 38))
    if kind == "pro2":
        return dict(left_stick=(75, 68), right_stick=(191, 102), dpad=(112, 102),
                    face=(235, 68), minus=(117, 44), plus=(193, 44),
                    capture=(137, 65), home=(173, 65), chat=(155, 122))
    if kind == "dualsense":
        return dict(pad=(165, 53), dpad=(65, 70), glyphs=(265, 70),
                    left_stick=(114, 111), right_stick=(216, 111),
                    home=(165, 111), minus=(91, 39), plus=(239, 39))
    if kind in ("ds4", "dualsense"):
        return dict(pad=(w/2, 46), dpad=(60, 65), glyphs=(w-60, 65),
                    left_stick=(w/2-51, 105), right_stick=(w/2+51, 105),
                    home=(w/2, 105), minus=(96, 32), plus=(w-96, 32))
    return dict(left_stick=(62, 61), right_stick=(w-108, 101), dpad=(106, 102),
                face=(w-60, 61), minus=(w/2-42, 49), plus=(w/2+42, 49),
                capture=(w/2-21, 67), home=(w/2+21, 67))


def _paint_box(painter: QPainter, rect: QRectF, quat, *, tall: bool) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#141820"))
    painter.drawRoundedRect(rect, 6, 6)
    hx, hy, hz = (0.28, 0.9, 0.18) if tall else (0.85, 0.42, 0.18)
    corners = []
    for x in (-hx, hx):
        for y in (-hy, hy):
            for z in (-hz, hz):
                corners.append(rotate_vec(quat, (x, y, z)))
    origin = rect.center()

    def project(point):
        return QPointF(origin.x() + (point[0] - point[2] * 0.45) * 28, origin.y() - (point[1] + point[2] * 0.25) * 22)

    edges = (
        (0, 1), (2, 3), (4, 5), (6, 7),  # z
        (0, 2), (1, 3), (4, 6), (5, 7),  # y
        (0, 4), (1, 5), (2, 6), (3, 7),  # x
    )
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(HOT, 1.3))
    for a, b in edges:
        painter.drawLine(project(corners[a]), project(corners[b]))
