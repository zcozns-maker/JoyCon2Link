"""Hardware-free routing and resize checks for the Basic home screen."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.protocol.ids import Model
from joycon2link.protocol.report import Button
from joycon2link.ui.home import BasicHome


@pytest.fixture
def home():
    app = QApplication.instance() or QApplication([])
    owner = QWidget()
    owner.hub = Hub(AppConfig())
    view = BasicHome(owner)
    view.setParent(None)
    view.show()
    app.processEvents()
    yield view
    view.close()
    owner.close()
    app.processEvents()


def _attach_pair(view):
    hub = view.hub
    for addr, side in (("aa:bb:cc:dd:ee:02", Model.LEFT), ("aa:bb:cc:dd:ee:01", Model.RIGHT)):
        hub.attach(addr, side, interval_ms=7.5, latency=0, supervision_ms=2000,
                   dle_tx_octets=251, mtu=247)
        hub.on_report(addr, bytes(64), host_time=0.)
    view.refresh(hub.snapshot())


def test_empty_home_actions_and_reconnect(home):
    events = []
    home.pair_requested.connect(lambda: events.append("pair"))
    home.help_requested.connect(lambda: events.append("help"))
    home.details_requested.connect(lambda: events.append("settings"))
    home.theme_requested.connect(lambda: events.append("theme"))
    home.studio_requested.connect(events.append)
    assert len(home.cards) == 1 and not home.cards[0].group
    assert not home.help.isHidden() and home.test.isHidden()
    home.help.click()
    home.cards[0].click()
    home.devices.click()
    home.settings.click()
    home.theme.click()
    assert events == ["help", "pair", "", "settings", "theme"]
    _attach_pair(home)
    assert home.help.isHidden() and not home.test.isHidden()
    assert len(home.cards) == 1 and len(home.cards[0].group) == 2
    assert home.cards[0].status == "Connected"
    home.cards[0].click()
    assert events[-1] == "aa:bb:cc:dd:ee:02"
    home.order.click()
    assert len(home.cards) == 4
    home.cards[-1].click()
    assert events[-1] == "pair"
    QTest.keyClick(home.back, Qt.Key_Escape)
    assert not home.players
    for addr in list(home.hub.controllers):
        home.hub.detach(addr, "disconnected")
    home.refresh(home.hub.snapshot())
    assert not home.cards[0].group


def test_join_split_swap_and_direct_guard(home):
    _attach_pair(home)
    home.show_players()
    home.join.click()
    assert home.hub.cfg.player_layout == "l_p1"
    assert [c.group[0]["model"] for c in home.cards[:2]] == ["left", "right"]
    home.swap.click()
    assert home.hub.cfg.player_layout == "r_p1"
    assert [c.group[0]["model"] for c in home.cards[:2]] == ["right", "left"]
    home.join.click()
    assert home.hub.cfg.player_layout == "dual"
    assert len(home.cards[0].group) == 2
    # A session can start between drawing and a click. It owns the layout.
    home.hub.direct = object()
    home.join.click()
    assert home.hub.cfg.player_layout == "dual" and home.join.isHidden()


def test_dashboard_only_reads_display_edges(home):
    _attach_pair(home)
    QApplication.processEvents()
    row = home.cards[0].group[1]
    live = home.hub.controllers[row["address"]]
    live.physical_buttons = int(Button.A)
    live.last_right = (0.001, -0.002)
    home.frame_tick()
    state = home.cards[0].states[1]
    assert "A" in state.pressed
    assert (state.right.x, state.right.y) == (0., 0.)
    assert live.last_right == (0.001, -0.002)
    assert live.physical_buttons == int(Button.A)


@pytest.mark.parametrize("light", [True, False])
def test_grid_at_desktop_and_high_zoom(home, light):
    _attach_pair(home)
    home.hub.on_hid_sample("pro", model=Model.PRO, kind="generic", buttons=0, left=(0., 0.),
                           right=(0., 0.), motion=None, battery_mv=None, path="usb",
                           vendor=0x054c, product=0x0ce6, product_name="DualSense")
    home.refresh(home.hub.snapshot())
    assert [c.number for c in home.cards] == ["P1", "P2"]
    home.set_light(light)
    for width, height in ((1100, 720), (640, 400), (853, 480)):
        for page in (home.show_home, home.show_players):
            page()
            home.resize(width, height)
            QApplication.processEvents()
            home.frame_tick()
            QApplication.processEvents()
            assert home.width() == width and home.height() == height
            assert home.scroll.horizontalScrollBar().maximum() == 0
            for index, card in enumerate(home.cards):
                assert home.board.rect().contains(card.geometry())
                assert all(not card.geometry().intersects(other.geometry()) for other in home.cards[:index])
            assert not home.grab().isNull()
