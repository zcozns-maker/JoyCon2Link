"""Logical control evidence from the offline SDL mapping snapshot."""
import os
from unittest.mock import Mock

from joycon2link.controller_db import FEATURES, parse, search


def test_mapping_controls_and_partial_axes():
    # Same binding example as core/tests/catalog.cpp.
    line = ("xinput,Test,+rightx:b1,-rightx:b2,righty:a5~,+leftx:b3,"
            "lefttrigger:-a2,righttrigger:b4,paddle1:b5,dpup:h0.1,"
            "a:b0,a:b0,guide:,touchpad:bad,dpdown:h0.0,gyro:b6,platform:Linux,")
    row, = parse([line])
    assert row.controls == {"rightx", "righty", "lefttrigger", "righttrigger", "paddle1", "dpup", "a"}
    assert row.features == ("Right stick axes", "Triggers", "Paddles")
    assert row.line == line
    empty, = parse(["xinput,Test,crc:b1,hint:b2,platform:Windows,"])
    assert not empty.controls and not empty.features


def test_feature_search_combines_with_id_and_platform():
    matches = list(search("28DE:11FF", "windows", feature="Triggers"))
    assert matches
    for row in matches:
        assert row.hardware_id == "28de:11ff" and row.platform == "Windows"
        assert {"lefttrigger", "righttrigger"} <= row.controls
    assert not list(search("28DE:11FF", feature="Paddles"))
    assert any("paddle1" in row.controls for row in search("PADDLE1"))
    assert all("a" in row.controls for row in search(control="A"))
    assert not list(search(control="gyro"))
    assert all(any(search(feature=feature)) for feature in FEATURES)


def test_community_filters_are_read_only():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from joycon2link.ui.catalog import Catalog

    app = QApplication.instance() or QApplication([])
    page = Catalog(Mock())
    try:
        assert page.feature.isHidden()
        page.filter.setCurrentText("Community mappings")
        assert not page.feature.isHidden()
        page.platform.setCurrentText("Windows")
        page.feature.setCurrentText("Triggers")
        page.find.setText("28de:11ff")
        matches = list(search("28de:11ff", "Windows", feature="Triggers"))
        assert page.table.topLevelItemCount() == len(matches)
        assert "Triggers" in page.table.currentItem().text(3)
        assert matches[0].guid in page.info.text()
        assert matches[0].line == page.table.currentItem().toolTip(3)
        page.feature.setCurrentText("Right trigger")
        assert page.table.topLevelItemCount() == len(list(search("28de:11ff", "Windows", control="righttrigger")))
        page.feature.setCurrentText("Paddles")
        assert page.table.topLevelItemCount() == 0
        assert not page.test.isEnabled() and not page.challenge.isEnabled()
        page.filter.setCurrentText("Hardware index")
        assert page.platform.isHidden() and page.feature.isHidden()
    finally:
        page.close()
        app.processEvents()
