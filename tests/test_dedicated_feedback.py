"""Dedicated adapter regression tests with no USB access."""
import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from joycon2link.ble.radio import pump_dedicated_feedback
from joycon2link.ble.vibration import BleRumble
from joycon2link.protocol.commands import player_leds
from joycon2link.protocol.ids import Model
from joycon2link.protocol.rumble import encode_band_packet, encode_rumble_packet


async def exercise(model, initial, after_first=(), frames=(), *, cancel=False):
    hub = Mock()
    command = AsyncMock()
    wake = asyncio.Event()
    done = asyncio.Event()
    queue = list(initial)
    packets = []

    def drain(address):
        assert address == "hand"
        batch = list(queue)
        queue.clear()
        return batch

    async def send(packet):
        packets.append(packet)
        if len(packets) == 1:
            queue.extend(after_first)
            if after_first:
                wake.set()
        if cancel or packet[2:] == encode_rumble_packet(0, 0)[2:]:
            done.set()

    hub.drain_feedback.side_effect = drain
    motor = BleRumble(model, send, lambda: True, Mock(side_effect=frames))
    task = asyncio.create_task(pump_dedicated_feedback(hub, "hand", command, motor, wake))
    try:
        await asyncio.wait_for(done.wait(), 1.5)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    hub.note.assert_not_called()
    assert not motor.needs_stop
    return packets, command


@pytest.mark.parametrize("model", [Model.LEFT, Model.RIGHT, Model.PRO])
def test_explicit_stop_interrupts_active_effect_and_preserves_header(model):
    packets, cmd = asyncio.run(exercise(model, [("rumble", 255)],
                                         [("led", 3), ("rumble", 0)]))
    assert packets == [encode_rumble_packet(i, amp, pro=model is Model.PRO)
                       for i, amp in [(1, 453), (2, 0)]]
    cmd.write_value.assert_awaited_once_with(player_leds(3), with_response=False)


def test_direct_keeps_separate_bands_during_led_change():
    packets, cmd = asyncio.run(exercise(Model.LEFT, [("rumble", "direct")],
                                         [("led", 1)], [(40, 300), (120, 5), None]))
    assert packets == [encode_band_packet(1, 40, 300), encode_band_packet(2, 120, 5),
                       encode_rumble_packet(3, 0)]
    cmd.write_value.assert_awaited_once_with(player_leds(1), with_response=False)


def test_cancel_sends_final_stop():
    packets, _ = asyncio.run(exercise(Model.PRO, [("rumble", "reject")], cancel=True))
    assert packets == [encode_rumble_packet(1, 453, pro=True), encode_rumble_packet(2, 0, pro=True)]


def test_zero_request_alone_still_writes_a_stop():
    packets, _ = asyncio.run(exercise(Model.RIGHT, [("rumble", 0)]))
    assert packets == [encode_rumble_packet(1, 0)]
