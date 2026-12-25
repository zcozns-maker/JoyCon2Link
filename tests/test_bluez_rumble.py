"""Exercise the Linux BLE writer without claiming a radio."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from joycon2link.ble.bluez import session
from joycon2link.protocol.commands import player_leds
from joycon2link.protocol.ids import CHAR_COMMAND, Model, vibration_uuid
from joycon2link.protocol.rumble import encode_band_packet, encode_rumble_packet


class Hand:
    def __init__(self, model, *batches):
        self.model = model
        self.stop = asyncio.Event()
        self.writes = []
        self.packets = []
        self.hub = Mock()
        self.hub.led_mask_for.return_value = 1
        self.hub.link_paused.return_value = False
        pending = iter(batches)
        self.hub.drain_feedback.side_effect = lambda _: next(pending, [])
        self.client = SimpleNamespace(address="AB", mtu_size=64, is_connected=True,
                                      start_notify=AsyncMock(), services=Mock(),
                                      write_gatt_char=self.write)
        self.on_motor = AsyncMock()

    async def write(self, char, data, *, response):
        assert not response
        self.writes.append((char, data))
        if char == vibration_uuid(self.model):
            self.packets.append(data)
            await self.on_motor()
            if data == encode_rumble_packet(len(self.packets), 0, pro=self.model is Model.PRO):
                self.stop.set()

    async def run(self):
        cfg = SimpleNamespace(feature_gap_s=0, stale_after_s=2.)
        await asyncio.wait_for(session(self.client, self.model, cfg, self.hub, self.stop), 2)
        self.hub.detach.assert_called_once_with("ab", "BlueZ session ended")


@pytest.mark.parametrize("model", [Model.LEFT, Model.RIGHT])
def test_direct_follows_hub_until_expiry_and_does_not_block_leds(model):
    hand = Hand(model, [("rumble", "direct")], [("led", 7), ("rumble", 120)])
    hand.hub.direct_rumble_frame.side_effect = [(300, 70), (40, 410), None]
    asyncio.run(hand.run())
    assert hand.packets == [encode_band_packet(1, 300, 70), encode_band_packet(2, 40, 410),
                            encode_band_packet(3, 0, 0)]
    assert [call.args for call in hand.hub.direct_rumble_frame.call_args_list] == [("ab",)] * 3
    assert hand.writes[-3] == (CHAR_COMMAND, player_leds(7))


def test_numeric_level_refreshes_and_stops_without_a_followup_command():
    hand = Hand(Model.PRO, [("rumble", 255)])
    asyncio.run(hand.run())
    assert len(hand.packets) >= 3
    assert hand.packets[:-1] == [encode_rumble_packet(i, 453, pro=True)
                                for i in range(1, len(hand.packets))]
    assert hand.packets[-1] == encode_rumble_packet(len(hand.packets), 0, pro=True)


def test_failed_active_write_still_attempts_stop():
    hand = Hand(Model.LEFT, [("rumble", "direct")])
    hand.hub.direct_rumble_frame.return_value = (0, 60)
    hand.on_motor.side_effect = [OSError("write not acknowledged"), None]
    asyncio.run(hand.run())
    assert hand.packets == [encode_band_packet(1, 0, 60), encode_band_packet(2, 0, 0)]


def test_cancel_during_pattern_stops_motor_before_detaching():
    async def exercise():
        hand = Hand(Model.RIGHT, [("rumble", "tick")])
        started = asyncio.Event()

        async def delay_first_write():
            hand.hub.detach.assert_not_called()
            if len(hand.packets) == 1:
                started.set()
                await asyncio.Event().wait()

        hand.on_motor.side_effect = delay_first_write
        task = asyncio.create_task(hand.run())
        await asyncio.wait_for(started.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert hand.packets == [encode_rumble_packet(1, 151), encode_rumble_packet(2, 0)]
        hand.hub.detach.assert_called_once()

    asyncio.run(exercise())


def test_disconnected_motor_is_not_written_again():
    hand = Hand(Model.LEFT, [("rumble", 255), ("rumble", 140)])
    hand.on_motor.side_effect = lambda: setattr(hand.client, "is_connected", False)
    asyncio.run(hand.run())
    assert hand.packets == [encode_rumble_packet(1, 453)]


def test_missing_vibration_characteristic_does_not_prevent_led_writes():
    hand = Hand(Model.RIGHT, [("rumble", "direct"), ("led", 6)])
    hand.client.services.get_characteristic.return_value = None
    hand.hub.link_paused.side_effect = [False, True]
    asyncio.run(hand.run())
    assert hand.packets == []
    assert hand.writes[-1] == (CHAR_COMMAND, player_leds(6))
    hand.hub.direct_rumble_frame.assert_not_called()
