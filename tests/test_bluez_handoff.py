"""Reproduce Bluetooth/USB races without a Linux radio or a USB grip."""
import asyncio
from unittest.mock import AsyncMock, Mock, patch

import pytest

from joycon2link.ble.bluez import _blocked, _connect_hand
from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.protocol.ids import Model


def attach(hub, address, source):
    hub.attach(address, Model.LEFT, interval_ms=None, latency=None,
               supervision_ms=None, dle_tx_octets=None, mtu=64, source=source)


def make_hub():
    hub = Hub(AppConfig(usb_grip=True, idle_sleep_minutes=1))
    hub.clock = lambda: 0.
    hub.usb_scan_finished()
    return hub


def test_startup_wait_is_bounded_even_if_grip_scan_never_finishes():
    hub = Hub(AppConfig(usb_grip=True))
    stop = asyncio.Event()
    hub.clock = lambda: hub._started_at
    assert _blocked(hub, stop, "left", Model.LEFT)
    hub.clock = lambda: hub._started_at + hub.USB_SCAN_WAIT_S
    assert not _blocked(hub, stop, "left", Model.LEFT)
    stop.set()
    assert _blocked(hub, stop, "left", Model.LEFT)


def test_cancel_while_connecting_disconnects_client_without_attaching():
    async def run():
        hub = make_hub()
        ready = asyncio.Event()
        factory = Mock()
        client = factory.return_value

        async def hang():
            ready.set()
            await asyncio.Event().wait()

        client.connect = AsyncMock(side_effect=hang)
        client.disconnect = AsyncMock()
        task = asyncio.create_task(_connect_hand(factory, asyncio.Lock(), "device", "left",
                                                  Model.LEFT, hub.cfg, hub, asyncio.Event()))
        await asyncio.wait_for(ready.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 1)
        client.disconnect.assert_awaited_once()
        assert not hub.controllers
    asyncio.run(run())


def test_usb_probe_does_not_permanently_block_bluetooth():
    hub = make_hub()
    stop = asyncio.Event()
    hub.usb_seen(Model.LEFT, True)
    assert _blocked(hub, stop, "left", Model.LEFT)
    assert not _blocked(hub, stop, "right", Model.RIGHT)
    hub.clock = lambda: hub.USB_GRACE_S + 1
    assert not _blocked(hub, stop, "left", Model.LEFT)
    hub.usb_seen(Model.LEFT, False)
    assert _blocked(hub, stop, "left", Model.LEFT)
    hub.clock = lambda: hub.USB_GRACE_S + hub.UNPLUG_SETTLE_S + 2
    hub.poll_unplugged()
    assert not _blocked(hub, stop, "left", Model.LEFT)


@pytest.mark.parametrize("phase", ["waiting", "connecting", "ready"])
def test_bluez_rechecks_grip_when_connection_completes(phase):
    async def run():
        hub = make_hub()
        gate = asyncio.Lock()
        stop = asyncio.Event()
        factory = Mock()
        client = factory.return_value
        client.disconnect = AsyncMock()

        async def connecting():
            if phase == "connecting":
                hub.usb_seen(Model.LEFT, True)

        client.connect = AsyncMock(side_effect=connecting)
        assert not _blocked(hub, stop, "left", Model.LEFT)
        with patch("joycon2link.ble.bluez.session", new_callable=AsyncMock) as session:
            async with gate:
                task = asyncio.create_task(_connect_hand(
                    factory, gate, "device", "left", Model.LEFT, hub.cfg, hub, stop))
                await asyncio.sleep(0)
                if phase == "waiting":
                    hub.usb_seen(Model.LEFT, True)
            await asyncio.wait_for(task, 1)
            assert session.await_count == int(phase == "ready")
            assert client.connect.await_count == int(phase != "waiting")
            assert client.disconnect.await_count == int(phase != "waiting")
            if phase == "waiting":
                factory.assert_not_called()
    asyncio.run(run())


@pytest.mark.parametrize("source", ["ble", "winrt", "bluez"])
def test_wired_takeover_clears_seated_hand_and_rejects_late_input(source):
    hub = make_hub()
    hub.on_link_release = Mock()
    attach(hub, "left", source)
    hub.controllers["left"].grip_report_state = True
    attach(hub, "USB-left", "usb")
    hub.on_link_release.assert_called_once_with("left")
    hub.on_report("left", bytes(63))
    assert not hub.controllers["left"].connected
    assert not hub.controllers["left"].has_input
    assert hub.usb_active(Model.LEFT)


def test_bluez_idle_sleep_leaves_usb_alone():
    hub = make_hub()
    hub.on_link_release = Mock()
    attach(hub, "left", "bluez")
    attach(hub, "USB-left", "usb")
    for live in hub.controllers.values():
        live.last_activity = 0.
    hub.clock = lambda: 61.
    hub.poll_idle()
    hub.on_link_release.assert_called_once_with("left")
    assert hub.controllers["left"].idle_sleeping
    assert not hub.controllers["USB-left"].idle_sleeping
