"""Offscreen renders of the controller cards at the sizes that failed on hardware."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QApplication, QWidget

from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.protocol.ids import Model
from joycon2link.ui.gui import MainWindow
from joycon2link.ui.pad_art import PadCanvas

SHOTS = (
    (960, 640, "layout-960x640.png"),
    (1280, 800, "layout-1280x800.png"),
    (1920, 1040, "layout-1920x1040.png"),
)


def _window():
    app = QApplication.instance() or QApplication([])
    hub = Hub(AppConfig())
    hub.dsu_endpoint = "127.0.0.1:26760"
    hub.attach(
        "aa:bb:cc:dd:ee:02",
        Model.LEFT,
        interval_ms=7.5,
        latency=0,
        supervision_ms=2000,
        dle_tx_octets=251,
        mtu=247,
    )
    hub.attach(
        "aa:bb:cc:dd:ee:01",
        Model.RIGHT,
        interval_ms=7.5,
        latency=0,
        supervision_ms=2000,
        dle_tx_octets=251,
        mtu=247,
    )
    body = bytearray(64)
    body[0:4] = (1).to_bytes(4, "little")
    hub.on_report("aa:bb:cc:dd:ee:02", bytes(body), host_time=0.0)
    hub.on_report("aa:bb:cc:dd:ee:01", bytes(body), host_time=0.01)
    hub.on_hid_sample(
        "0e6f:0186:30317d80ab45",
        model=Model.PRO,
        kind="generic",
        buttons=0,
        left=(0.0, 0.0),
        right=(0.0, 0.0),
        motion=None,
        battery_mv=None,
        path="pdp",
        vendor=0x0E6F,
        product=0x0186,
        product_name="Lic Pro Controller",
    )
    window = MainWindow(hub, __import__("threading").Event())
    return app, window


def _overlaps(root: QWidget) -> list[str]:
    found: list[str] = []

    def walk(widget: QWidget) -> None:
        children = [
            child
            for child in widget.children()
            if isinstance(child, QWidget) and not child.isHidden() and child.width() > 8 and child.height() > 8
        ]
        boxes: list[tuple[QWidget, QRect]] = []
        for child in children:
            rect = child.geometry().adjusted(3, 3, -3, -3)
            if rect.width() < 4 or rect.height() < 4:
                continue
            for other, other_rect in boxes:
                if rect.intersects(other_rect):
                    found.append(f"{child.objectName() or child.metaObject().className()} overlaps {other.objectName() or other.metaObject().className()}")
            boxes.append((child, rect))
            walk(child)

    walk(root)
    return found


def test_cards_keep_their_aspect_at_three_window_sizes(tmp_path):
    app, window = _window()
    art = tmp_path
    os.makedirs("/opt/cursor/artifacts", exist_ok=True)
    try:
        window._show_tools()
        window.show()
        for width, height, name in SHOTS:
            window.resize(width, height)
            app.processEvents()
            window._sync_cards(window.hub.snapshot().controllers)
            app.processEvents()
            overlaps = _overlaps(window.card_host)
            assert overlaps == [], overlaps
            canvases = window.findChildren(PadCanvas)
            assert len(canvases) >= 3
            for canvas in canvases:
                assert canvas.height() >= 160
                assert canvas.height() <= 260
                ratio = canvas.width() / canvas.height()
                design = canvas.design_ratio
                assert abs(ratio - design) / design < 0.05, (canvas.kind, ratio, design)
            image = window.grab()
            image.save(str(art / name))
            image.save(f"/opt/cursor/artifacts/{name}")
        assert window.card_host.maximumWidth() == 1100
        assert window.pair_card is not None
    finally:
        window.shutdown()


def test_join_split_sizing_stays_stable():
    app, window = _window()
    try:
        window._show_tools()
        window.show()
        for mode in ("dual", "l_p1", "r_p1", "dual"):
            window.hub.set_player_layout(mode)
            for width, height, _ in SHOTS:
                window.resize(width, height)
                for _ in range(5):
                    window._sync_cards(window.hub.snapshot().controllers)
                    app.processEvents()
                assert not _overlaps(window.card_host)
                cards = list(window._cards.values())
                assert len({card.x() for card in cards}) <= 2
                heights = [card.detail.minimumHeight() for card in cards]
                window._sync_cards(window.hub.snapshot().controllers)
                app.processEvents()
                assert heights == [card.detail.minimumHeight() for card in cards]
    finally:
        window.shutdown()


def test_rounded_canvas_stays_in_slot_in_both_views():
    from joycon2link.ui.pad_art import PadSlot, _DESIGN

    app = QApplication.instance() or QApplication([])
    canvas = PadCanvas()
    slot = PadSlot(canvas)
    try:
        for kind in _DESIGN:
            canvas.kind = kind
            for sideways in ((False, True) if kind.startswith("joycon") else (False,)):
                canvas.sideways = sideways
                canvas._apply_size()
                minimum = canvas.minimumSize()
                for dx, dy in ((2, 301), (301, 2), (53, 51)):
                    slot.resize(minimum.width() + dx, minimum.height() + dy)
                    slot.fit()
                    assert slot.rect().contains(canvas.geometry()), (kind, sideways, dx, dy)
                    for depth in (False, True):
                        canvas.depth = depth
                        canvas.orbit = (.74, -.65)
                        assert not canvas.grab().isNull()
    finally:
        slot.close()
        app.processEvents()


def test_trigger_fill_and_bumper_geometry(monkeypatch):
    from joycon2link.protocol.report import Button
    from joycon2link.ui import depth
    from joycon2link.ui.view_model import view_state

    app = QApplication.instance() or QApplication([])
    canvas = PadCanvas()
    canvas.kind = "xbox"
    canvas._apply_size()
    original = depth.box
    shapes = {}

    def record(x, y, w, h, radius):
        if x == 60:
            shapes[h] = (y, w)
        return original(x, y, w, h, radius)

    monkeypatch.setattr(depth, "box", record)
    try:
        for solid in (False, True):
            canvas.depth = solid
            for amount in (.5, 1.):
                canvas.state = view_state({"physical_buttons": int(Button.ZL),
                                           "triggers": (amount, 0.)})
                shapes.clear()
                assert not canvas.grab().isNull()
                assert shapes[3][1] == 42 * amount
                assert shapes[7][0] == 16  # Bumper stays fixed.
                assert shapes[15][0] == 12 + (3.5 * amount if solid else 0.)
    finally:
        canvas.close()
        app.processEvents()


def test_sideways_orbit_follows_screen_drag_and_resets_on_replacement():
    from types import SimpleNamespace
    from PySide6.QtCore import QPointF

    app = QApplication.instance() or QApplication([])
    canvas = PadCanvas()
    canvas.depth = True

    def drag(dx, dy):
        canvas.orbit = (0., 0.)
        canvas.mousePressEvent(SimpleNamespace(button=lambda: Qt.LeftButton, position=QPointF))
        delta = QPointF(dx * canvas.width(), dy * canvas.height())
        canvas.mouseMoveEvent(SimpleNamespace(position=lambda: delta))
        canvas.mouseReleaseEvent(None)
        return canvas.orbit

    try:
        for side, sign in (("left", -1), ("right", 1)):
            canvas.set_sample({"model": side, "address": side, "mode": "sideways"})
            assert canvas.orbit == (0., 0.)
            assert drag(.125, 0) == (0., sign * .25)
            assert drag(0, .125) == (sign * .25, 0.)
        canvas.set_sample({"model": "pro", "address": "pro"})
        assert canvas.orbit == (0., 0.)
        assert drag(.125, .125) == (.25, -.25)
        canvas.depth = False
        assert drag(.125, .125) == (0., 0.)
    finally:
        canvas.close()
        app.processEvents()


def test_touch_markers_stay_on_the_projected_pad(monkeypatch):
    from joycon2link.ui import depth
    from joycon2link.ui.view_model import view_state

    app = QApplication.instance() or QApplication([])
    canvas = PadCanvas()
    points = [(u, v) for u in (0., .5, 1.) for v in (0., .5, 1.)]
    canvas.state = view_state({"touches": points})
    original = depth.Model.draw
    paths = []

    def record(self, path, z, *args, **kwargs):
        original(self, path, z, *args, **kwargs)
        paths.append(self.p.worldTransform().map(path))

    original_touch = depth.Model.touch
    frames = []

    def capture(self):
        paths.clear()
        original_touch(self)
        frames.append((paths[0], paths[-len(points):]))

    monkeypatch.setattr(depth.Model, "draw", record)
    monkeypatch.setattr(depth.Model, "touch", capture)
    try:
        for kind in ("ds4", "dualsense"):
            canvas.kind = kind
            canvas._apply_size()
            for size in canvas._limits():
                canvas.resize(*size)
                for solid, orbit in ((False, (0., 0.)), (True, (.8, .8)), (True, (-.66, -.47))):
                    canvas.depth, canvas.orbit = solid, orbit
                    frames.clear()
                    assert not canvas.grab().isNull()
                    assert frames
                    pad, markers = frames[-1]
                    assert all(pad.contains(marker) for marker in markers), (kind, size, orbit)
    finally:
        canvas.close()
        app.processEvents()
