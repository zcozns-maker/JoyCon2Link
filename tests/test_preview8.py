from unittest.mock import Mock
import json
import socket
import pytest
from joycon2link.config import AppConfig, load_config, save_config
from joycon2link.hub import Hub, Model
from joycon2link.protocol.report import Button
from joycon2link.input.layouts import device_key, compile_layout
from joycon2link.input.legends import legends
from joycon2link.output.families import TYPES, resolve
from joycon2link.output.vigem import VirtualPads
from joycon2link.output import labels
from joycon2link.dev_catalog import catalog, connected, database


def feed(h, key="private-device", pid=0x09cc, bits=0):
    h.on_hid_sample(key, model=Model.PRO, kind="ds4", buttons=bits, left=(.45,0),
                    right=(0,0), motion=None, battery_mv=None, vendor=0x054c,
                    product=pid, triggers=(.31,.81))


@pytest.mark.parametrize("kind", TYPES)
def test_defaults_and_override(kind):
    expected = "ds4" if kind in ("ds3","ds4","dualsense") else "xbox360"
    assert resolve(kind,{}, "xbox360")==expected
    for target in ("ds4","xbox360"):
        assert resolve(kind,{kind:target},"xbox360")==target
        assert resolve(kind,{kind:target},"none")=="none"


def test_mixed_replacement_and_analog():
    h=Hub(AppConfig())
    feed(h,"one")
    feed(h,"two",0x0ce6)
    h.cfg.translations={"ds4":"xbox360"}
    assert h.virtual_plan()=={"one":"xbox360","two":"ds4"}
    pads=VirtualPads("xbox360",factory=lambda key:[("dummy",Mock())])
    pads.sync(*h.gamepad_targets(),kinds=h.virtual_plan())
    a,b=[pads._devices[k][0][1] for k in ("one","two")]
    a.left_trigger_float.assert_called_with(.31)
    b.right_trigger_float.assert_called_with(.81)
    h.cfg.translations={}
    pads.sync(*h.gamepad_targets(),kinds=h.virtual_plan())
    a.unplug.assert_called_once()
    b.unplug.assert_not_called()
    assert pads._devices["two"][0][1] is b
    assert pads._devices["one"][0][1] is not a


def test_settings_saved(tmp_path):
    path=tmp_path/"prefs.toml"
    cfg=AppConfig(translations={"ds4":"xbox360","generic":"ds4"},share_labels=True,depth_view=False)
    save_config(path,cfg)
    new=load_config(path)
    assert new.share_labels and not new.depth_view and new.translations==cfg.translations


def test_labels_socket(monkeypatch):
    h=Hub(AppConfig())
    h.pad_layouts[device_key("private-device")]=compile_layout({"A":"B","B":"A"})
    feed(h,bits=Button.A)
    service=labels.LabelService()
    names=lambda hub,r:legends(r)
    monkeypatch.setattr(labels,"ENDPOINT",("127.0.0.1",0))
    service.tick(h,names)
    assert service.sock is None
    h.cfg.share_labels=True
    service.tick(h,names)
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.settimeout(.35)
            s.connect(service.sock.getsockname())
            s.send(b"unsupported")
            s.send(labels.REQUEST)
            service.tick(h,names)
            raw=s.recv(65535)
            assert b"private-device" not in raw and b"physical_buttons" not in raw
            device=json.loads(raw)["devices"][0]
            assert device["sources"]["B"]==["A"]
            assert device["labels"]["A"]=="\u00d7"
            assert device["preferred_virtual"]=="ds4"
    finally:
        h.cfg.share_labels=False
        service.tick(h,names)
    assert service.sock is None


@pytest.mark.parametrize("hand,expected", [("left","DOWN"), ("right","X")])
def test_sideways_label_sources(hand,expected):
    h=Hub(AppConfig())
    r=dict(address="test",model=hand,mode="sideways",source="ble")
    device=labels.describe(h,r,legends(r))
    assert device["sources"]["A"]==[expected]
    assert len(device["sticks"])==4
    assert "SL_L" in device["labels"] if hand=="left" else "SL_R" in device["labels"]


def test_short_tap():
    h=Hub(AppConfig())
    feed(h,bits=Button.Y)
    feed(h,bits=0)
    assert h.viewer_frame("private-device")["physical_buttons"]==Button.Y
    assert not h.viewer_frame("private-device")["physical_buttons"]


def test_evidence(tmp_path):
    h=Hub(AppConfig())
    feed(h)
    observed=connected(h.snapshot().controllers)
    assert "reports received" in observed["054c:09cc"][1]
    path=tmp_path/"hardware.sqlite3"
    data=("054c:09cc","Other model","Local only","run1")
    assert database(path,"Controllers",data)==[data]
    assert not database(path,"Dongles")
    assert catalog()["054c:09cc"].status=="Partial"
    assert catalog(True)["2357:0604"].status=="Supported"
    assert catalog(True)["0bda:c820"].status=="Unsupported"


def test_projection():
    from PySide6.QtWidgets import QApplication
    from joycon2link.ui.pad_art import PadCanvas
    app=QApplication.instance() or QApplication([])
    canvas=PadCanvas()
    for model,product in [("left",0),("right",0),("pro",0x09cc),("pro",0x0ce6),("pro",0),("gamecube",0)]:
        canvas.set_sample(dict(model=model,product=product))
        canvas.depth=False
        flat=canvas.grab().toImage()
        canvas.depth=True
        depth=canvas.grab().toImage()
        assert not depth.isNull() and depth!=flat
    canvas.close()

