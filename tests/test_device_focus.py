"""Offscreen Device Focus checks, including live handoff without real pads."""
import os
from types import SimpleNamespace
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from joycon2link.config import AppConfig
from joycon2link.protocol.report import Button
from joycon2link.ui.pad_art import display_state, model_kind
from joycon2link.ui.studio import MODELS, Studio


@pytest.fixture
def app():
    application = QApplication.instance() or QApplication([])
    previous = application.palette()
    yield application
    application.setPalette(previous)
    application.processEvents()


def hub(*controllers):
    return SimpleNamespace(cfg=AppConfig(), viewer_frame=Mock(return_value={}),
                           snapshot=Mock(return_value=SimpleNamespace(controllers=controllers)))


def test_all_preview_models_render_and_only_three_d_rotates(app):
    fake = hub()
    studio = Studio(fake)
    studio.resize(900, 520)
    studio.show()
    studio.test.click()
    for kind in MODELS.values():
        studio.source.setCurrentIndex(studio.source.findData(kind))
        assert not studio.live and studio.canvas.kind == kind
        assert not studio.mapping.isVisible()
        studio.mode.button(0).click()
        app.processEvents()
        outline = studio.canvas.grab().toImage()
        studio.canvas.orbit = (.50, .29)
        assert outline == studio.canvas.grab().toImage()
        studio.mode.button(1).click()
        rotated = studio.canvas.grab().toImage()
        assert rotated != outline
        studio.reset()
        front = studio.canvas.grab().toImage()
        assert front != rotated
        key = "A" if "A" in studio.buttons else "UP"
        studio.buttons[key].click()
        assert key in studio.canvas.state.pressed
        assert studio.canvas.grab().toImage() != front
    fake.viewer_frame.assert_not_called()
    studio.close()


@pytest.mark.parametrize("light", [False, True])
def test_device_focus_reflows_small_windows_and_preserves_selection(app, light):
    palette = app.palette()
    palette.setColor(QPalette.Window, QColor("white" if light else "black"))
    app.setPalette(palette)
    studio = Studio(hub())
    studio.show()
    studio.source.setCurrentIndex(studio.source.findData("joycon2-r"))
    studio.test.click()
    studio.mode.button(0).click()
    for width, height in ((1080, 640), (640, 360), (480, 320), (920, 480)):
        studio.resize(width, height)
        app.processEvents()
        assert studio.width() == width and studio.height() == height
        assert studio.source.isVisible() == (width < 850)
        assert studio.rail.isVisible() == (width >= 850)
        assert studio.source.currentData() == "joycon2-r"
        assert studio.canvas.parentWidget().rect().contains(studio.canvas.geometry())
        assert studio.rect().contains(studio.test.geometry())
        assert not studio.canvas.grab().isNull()
    studio.close()


def test_live_frame_mapping_and_hotplug(app):
    owner = QWidget()
    owner.open_mapping = Mock()
    other = dict(address="first", label="First", model="right", connected=True)
    device = dict(address="second", label="Second", product=0x0ce6, connected=True)
    fake = hub(other, device)
    fake.viewer_frame.return_value = dict(physical_buttons=Button.A | Button.R)
    studio = Studio(fake, owner, "second")
    studio.show()
    studio.test.click()
    studio.mode.button(int(not fake.cfg.depth_view)).click()
    studio.frame()
    assert studio.buttons["A"].isChecked() and studio.buttons["R"].isChecked()
    assert studio.canvas.depth != fake.cfg.depth_view
    fake.snapshot.return_value.controllers = [device]
    studio.refresh()
    assert studio.source.currentData() == "second"
    fake.snapshot.return_value.controllers = []
    studio.refresh()
    assert not studio.live and not studio.canvas.state.pressed
    assert studio.mapping.isHidden()
    fake.snapshot.return_value.controllers = [device]
    studio.refresh()
    studio.source.setCurrentIndex(studio.source.findData("second"))
    studio.mapping.click()
    owner.open_mapping.assert_called_once_with("second")
    assert not studio.timer.isActive()
    owner.close()


def test_display_remap_keeps_physical_positions():
    source = dict(physical_buttons=Button.A | Button.X)
    assert display_state(source, "sdl:pad", "dualsense").pressed == {"A", "Y"}
    assert display_state(source, "sdl:pad", "pro").pressed == {"B", "Y"}
    assert display_state(source, "sdl:pad", "xbox").pressed == {"A", "X"}
    assert display_state(source, "hid:pad", "ds4").pressed == {"A", "X"}
    assert source["physical_buttons"] == Button.A | Button.X
    assert model_kind(dict(model="gamecube")) == "gamecube"
    assert model_kind(dict(vendor=0x045e, product=0x0b13)) == "xbox"
    assert model_kind(dict(vendor=0x057e, product=0x2069)) == "pro2"
