"""Exercise Windows feedback failures without a radio or a paired controller."""
import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest

from joycon2link.ble import winrt_radio as radio
from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.protocol.ids import Model
from joycon2link.protocol.rumble import encode_rumble_packet


class Writer:
    def write_bytes(self, data):
        self.data = bytes(data)

    def detach_buffer(self):
        return self.data


@pytest.mark.parametrize("model", [Model.LEFT, Model.RIGHT, Model.PRO])
@pytest.mark.parametrize("scenario", ["status", "exception", "cancel", "failed_stop", "dead_link"])
def test_feedback_cleanup(monkeypatch, model, scenario):
    async def run():
        cfg = AppConfig(backend="winrt", feature_gap_s=0)
        hub = Hub(cfg)
        cmd = Mock()
        cmd.write_client_characteristic_configuration_descriptor_async = AsyncMock(return_value=0)
        cmd.write_value_async = AsyncMock(return_value=0)
        service = Mock()
        device = Mock(connection_status=1)
        device.get_gatt_services_for_uuid_async = AsyncMock(return_value=NS(status=0, services=[service]))
        monkeypatch.setattr(radio, "_tune_connection", AsyncMock())
        monkeypatch.setattr(radio, "_claim_bond", AsyncMock())
        ready = asyncio.Event()
        recovered = asyncio.Event()
        writes = []

        async def send(packet):
            assert not service.close.called and not device.close.called
            writes.append(packet)
            if len(writes) == 1:
                ready.set()
                if scenario in ("cancel", "dead_link"):
                    await asyncio.Event().wait()
                if scenario == "exception":
                    raise OSError("simulated radio error")
                if scenario == "status":
                    return 1
            if scenario == "failed_stop" and len(writes) == 2:
                return 1
            recovered.set()
            return 0

        vib = NS(write_value_async=send)
        service.get_characteristics_for_uuid_async = AsyncMock(
            side_effect=[NS(characteristics=[c]) for c in (cmd, cmd, vib)])
        queue = [("rumble", "tick")]
        hub.drain_feedback = lambda address: [queue.pop()] if queue else []
        stop = asyncio.Event()
        task = asyncio.create_task(radio._session(
            1, "pad", model, cfg, hub, stop, {}, NS(from_bluetooth_address_async=AsyncMock(return_value=device)),
            NS(NOTIFY=1), NS(SUCCESS=0), None, Writer, "0"*32, "1"*32, "2"*32, lambda **kw: [], None))
        try:
            await asyncio.wait_for(ready.wait(), 1)
            if scenario in ("cancel", "dead_link"):
                if scenario == "dead_link":
                    device.connection_status = 0
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await asyncio.wait_for(task, 1)
            else:
                await asyncio.wait_for(recovered.wait(), 1)
                stop.set()
                await asyncio.wait_for(task, 1)
            service.close.assert_called_once()
            device.close.assert_called_once()
            assert not hub.controllers["pad"].connected
            count = {"dead_link": 1, "failed_stop": 3}.get(scenario, 2)
            assert len(writes) == count
            for i, packet in enumerate(writes[1:], 2):
                assert packet == encode_rumble_packet(i, 0, pro=model is Model.PRO)
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    asyncio.run(run())
