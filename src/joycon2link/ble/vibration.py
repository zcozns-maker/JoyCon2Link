"""One serialized BLE vibration stream per controller, independent of transport."""
import asyncio
import logging

from joycon2link.protocol.ids import Model
from joycon2link.protocol.rumble import encode_band_packet, level_steps, rumble_steps

log = logging.getLogger(__name__)
REFRESH_S = 0.012


class BleRumble:
    def __init__(self, model, write, connected, direct_frame):
        self.pro = model is Model.PRO
        self.write = write
        self.connected = connected
        self.direct_frame = direct_frame
        self.counter = 0
        self.needs_stop = False
        self.direct = False
        self.steps = []
        self.started = 0.
        self.amplitude = 0

    @property
    def active(self):
        return self.direct or bool(self.steps)

    async def send(self, high, low):
        self.counter = (self.counter + 1) & 15
        packet = encode_band_packet(self.counter, high, low, pro=self.pro)
        # An interrupted write might already have reached the motor.
        active = bool(high or low)
        self.needs_stop |= active
        await self.write(packet)
        self.needs_stop = active

    async def close(self):
        self.direct = False
        self.steps.clear()
        try:
            if self.needs_stop and self.connected():
                await asyncio.wait_for(self.send(0, 0), .2)
        except Exception as exc:
            log.warning("Bluetooth vibration stop failed: %s", exc)

    async def refresh(self, value=None):
        """Follow live per-hand Direct frames, or advance a timed effect."""
        try:
            now = asyncio.get_running_loop().time()
            if value == "direct":
                self.direct = True
                self.steps.clear()
            if self.direct:
                frame = self.direct_frame()
                self.direct = frame is not None
                await self.send(*(frame or (0, 0)))
                return
            if value is not None:
                self.started = now
                if isinstance(value, str):
                    self.steps = rumble_steps(value)
                else:
                    level = int(value)
                    self.steps = level_steps(level, hold_s=.25) if level > 0 else [(0., 0)]
            if self.steps:
                while self.steps and now - self.started >= self.steps[0][0]:
                    _, self.amplitude = self.steps.pop(0)
                if self.amplitude or self.needs_stop or value is not None:
                    await self.send(self.amplitude, self.amplitude)
        except Exception as exc:
            log.info("Optional Bluetooth rumble unavailable: %s", exc)
            await self.close()
