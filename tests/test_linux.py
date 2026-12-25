import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from joycon2link.config import AppConfig
from joycon2link.ble.bluez import identify, session
from joycon2link.output.linux_pad import events, LinuxPad
from joycon2link.output.pad import PadState
from joycon2link.protocol.ids import Model, NINTENDO_COMPANY_ID, CHAR_INPUT


def test_sync_and_remembered():
    cfg = AppConfig()
    addr = "aa:bb:cc:dd:ee:01"
    data = bytearray.fromhex("01 00 03 7e 05 67 20 00 00 00 00 00 00 00 00 00")
    assert identify(addr, {NINTENDO_COMPANY_ID: data}, cfg) == (Model.LEFT, True)
    data[-1] = 1
    assert identify(addr, {NINTENDO_COMPANY_ID: data}, cfg)[0] is None
    cfg.remembered[addr.upper()] = "left"
    assert identify(addr, {}, cfg) == (Model.LEFT, False)
    assert identify("unknown", {}, cfg)[0] is None


def test_linux_gamepad_events():
    result = list(events(PadState(a=True, up=True, left=True, zl=True, left_stick=(.5, 1))))
    assert all(ev in result for ev in [(1,304,1), (3,16,-1), (3,17,-1), (3,1,-32767), (3,2,255)])
    pad = LinuxPad()
    pad.device = device = Mock()
    pad.write(PadState(a=True))
    pad.write(PadState(a=True))
    assert device.syn.call_count == 1
    pad.write(PadState())
    device.write.assert_called_with(1,304,0)
    pad.unplug()
    device.close.assert_called_once()


def test_no_uinput_does_not_interrupt_dsu(monkeypatch):
    monkeypatch.setattr("joycon2link.output.linux_pad.create_device", Mock(side_effect=PermissionError))
    pad = LinuxPad()
    pad.write(PadState())
    assert pad.device is None and pad.retry


def test_bluez_session():
    async def exercise():
        cfg = AppConfig()
        stop = asyncio.Event()
        hub = Mock()
        hub.led_mask_for.return_value = 1
        hub.link_paused.return_value = False
        hub.drain_feedback.side_effect = lambda address: (stop.set() or [])
        async def notify(char, callback):
            assert char == CHAR_INPUT
            callback(None, bytearray(7))
            for low in range(256):
                callback(None, bytes([low]) + bytes(62))
        client = SimpleNamespace(address="AB", mtu_size=64, is_connected=True,
                                 start_notify=notify, write_gatt_char=AsyncMock())
        await session(client, Model.LEFT, cfg, hub, stop)
        assert [call.args for call in hub.on_report.call_args_list] == [
            ("ab", bytes([low]) + bytes(62)) for low in range(256)
        ]
        hub.remember_device.assert_called_once_with("ab", Model.LEFT)
        hub.detach.assert_called_once()
        assert client.write_gatt_char.await_count > 1
    asyncio.run(exercise())


def test_bluez_motor_headers_and_stop():
    from joycon2link.protocol.ids import vibration_uuid
    from joycon2link.protocol.rumble import encode_rumble_packet, amplitude_from_byte

    async def exercise(model, header):
        cfg = AppConfig()
        cfg.feature_gap_s = 0
        stop = asyncio.Event()
        hub = Mock()
        hub.led_mask_for.return_value = 1
        hub.link_paused.return_value = False
        hub.drain_feedback.side_effect = lambda _: stop.set() or [("rumble", 255), ("rumble", 0)]
        client = SimpleNamespace(address="AB", mtu_size=64, is_connected=True,
                                 services=Mock(), start_notify=AsyncMock(), write_gatt_char=AsyncMock())
        await session(client, model, cfg, hub, stop)
        packets = [call.args[1] for call in client.write_gatt_char.await_args_list
                   if call.args[0] == vibration_uuid(model)]
        assert packets == [encode_rumble_packet(i, amplitude_from_byte(level), pro=header == 2)
                           for i, level in enumerate((255, 0), 1)]
        assert [p[0] for p in packets] == [header, header]

    for model, header in ((Model.PRO, 2), (Model.LEFT, 1), (Model.RIGHT, 1)):
        asyncio.run(exercise(model, header))
