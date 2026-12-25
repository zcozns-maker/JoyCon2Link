"""System Bluetooth via BlueZ. Never claim the Linux host adapter or overwrite bonds."""
import asyncio
import logging

from joycon2link.protocol.advertise import parse_manufacturer
from joycon2link.protocol.commands import (assert_no_pairing_write, enable_grip_buttons,
                                           player_leds, session_writes)
from joycon2link.protocol.ids import (CHAR_INPUT, CHAR_COMMAND, Model, NINTENDO_COMPANY_ID,
                                     vibration_uuid)
from joycon2link.protocol.rumble import encode_band_packet, level_steps, rumble_steps

log = logging.getLogger(__name__)


def identify(address, data, cfg):
    raw = data.get(NINTENDO_COMPANY_ID, b"")
    info = parse_manufacturer(raw) if raw else None
    known = next((m for key, m in cfg.remembered.items()
                  if key.split("/")[0].lower() == address.lower()), None)
    sync = bool(info and info.sync_advertisement)
    if known is None and (info is None or (cfg.require_sync and not sync)):
        return None, False
    if info:
        return info.model, sync
    return (Model(known) if known in {m.value for m in Model} else None), False


async def session(client, model, cfg, hub, stop):
    loop = asyncio.get_running_loop()
    address = client.address.lower()
    last = loop.time()
    accepting = True
    received = False
    def report(_, packet):
        nonlocal last, received
        # CHAR_INPUT starts with a 32-bit counter, not a command ID.
        if not accepting or not packet or len(packet) < 8:
            return
        hub.on_report(address, bytes(packet))
        last = loop.time()
        received = True

    async def send(char, data):
        await asyncio.wait_for(client.write_gatt_char(char, data, response=False), 3)

    vib = vibration_uuid(model)
    counter = 0
    needs_stop = False
    direct = False
    steps = []
    started = 0.
    amplitude = 0

    async def vibrate(high, low):
        nonlocal counter, needs_stop
        counter = (counter + 1) & 15
        packet = encode_band_packet(counter, high, low, pro=model is Model.PRO)
        # A cancelled or failed write may still have reached the motor.
        active = bool(high or low)
        needs_stop = needs_stop or active
        await send(vib, packet)
        needs_stop = active

    async def stop_vibration():
        try:
            if needs_stop and client.is_connected:
                await asyncio.wait_for(vibrate(0, 0), .2)
        except Exception as exc:
            log.warning("BlueZ vibration stop failed: %s", exc)

    async def refresh(value=None):
        # One GATT writer per hand. Keep polling the link and draining LEDs
        # while the current rumble is playing, including long Direct effects.
        nonlocal direct, steps, started, amplitude
        try:
            now = loop.time()
            if value == "direct":
                direct = True
                steps = []
            elif value is not None:
                started = now
                if isinstance(value, str):
                    steps = rumble_steps(value)
                else:
                    steps = level_steps(int(value), hold_s=.25) if value else [(0., 0)]
            if direct:
                frame = hub.direct_rumble_frame(address)
                direct = frame is not None
                await vibrate(*(frame or (0, 0)))
            elif steps:
                while steps and now - started >= steps[0][0]:
                    _, amplitude = steps.pop(0)
                if amplitude or needs_stop or value is not None:
                    await vibrate(amplitude, amplitude)
        except Exception as exc:
            direct = False
            steps = []
            log.info("Optional BlueZ rumble unavailable: %s", exc)
            await stop_vibration()

    hub.attach(address, model, interval_ms=None, latency=None, supervision_ms=None,
               dle_tx_octets=None, mtu=client.mtu_size, source="bluez")
    try:
        await client.start_notify(CHAR_INPUT, report)
        for index, payload in enumerate(session_writes(led_mask=hub.led_mask_for(address), rumble_sample=None)):
            assert_no_pairing_write(payload)
            await send(CHAR_COMMAND, payload)
            if not index:
                await asyncio.sleep(cfg.feature_gap_s)
        if model in (Model.LEFT, Model.RIGHT):
            try:
                await send(CHAR_COMMAND, enable_grip_buttons())
            except Exception as exc:
                hub.note(f"Grip setup unavailable: {exc}")
        remembered = False
        while not stop.is_set() and client.is_connected and not hub.link_paused(address):
            if loop.time() - last > cfg.stale_after_s:
                raise TimeoutError("Joy-Con reports stopped")
            if received and not remembered:
                hub.remember_device(address, model)
                remembered = True
            refreshed = False
            for kind, value in hub.drain_feedback(address):
                if not client.is_connected:
                    break
                try:
                    if kind == "led":
                        await send(CHAR_COMMAND, player_leds(int(value)))
                    elif kind == "grip_enable":
                        await send(CHAR_COMMAND, enable_grip_buttons())
                    # Direct owns this hand until its hub frame expires.
                    elif kind == "rumble" and not direct and client.services.get_characteristic(vib):
                        await refresh(value)
                        refreshed = True
                except Exception as exc:
                    log.info("Optional BlueZ feedback unavailable: %s", exc)
            if not refreshed and (direct or steps) and client.is_connected and not stop.is_set():
                await refresh()
            await asyncio.sleep(.012 if direct or steps else .02)
    finally:
        accepting = False
        try:
            await stop_vibration()
        finally:
            hub.detach(address, "BlueZ session ended")


async def run_bluez(cfg, hub, stop):
    from bleak import BleakClient, BleakScanner
    loop = asyncio.get_running_loop()
    sessions, next_try = {}, {}
    gate = asyncio.Lock()
    hub.dedicated = False
    hub.set_dongle("BlueZ • timing controlled by Linux")
    hub.note("Hold SYNC to connect. Linux Bluetooth does not take over console pairing.")

    async def hand(device, address, model):
        client = BleakClient(device, timeout=12)
        try:
            async with gate:
                await client.connect()
            await session(client, model, cfg, hub, stop)
        except Exception as exc:
            hub.note(f"BlueZ {model.label}: {exc}")
        finally:
            try:
                await asyncio.wait_for(client.disconnect(), 4)
            except Exception:
                log.debug("BlueZ disconnect failed", exc_info=True)

    def ended(address, task):
        sessions.pop(address, None)
        hub.take_link_release(address)
        next_try[address] = loop.time() + 1
        if not task.cancelled() and task.exception():
            hub.note(f"BlueZ: {task.exception()}")

    def discovered(device, ad):
        address = device.address.lower()
        if stop.is_set() or address in sessions or loop.time() < next_try.get(address, 0):
            return
        model, sync = identify(address, ad.manufacturer_data, cfg)
        if model is None or hub.usb_active(model) or hub.link_paused(address):
            return
        if not hub.idle_reconnect_allowed(address, sync=sync, advertisement=True):
            return
        task = sessions[address] = asyncio.create_task(hand(device, address, model))
        task.add_done_callback(lambda t: ended(address, t))

    def release(address):
        task = sessions.get(address)
        if task:
            task.cancel()
        else:
            hub.take_link_release(address)

    hub.on_link_release = lambda a: loop.call_soon_threadsafe(release, a)
    try:
        while not stop.is_set():
            try:
                async with BleakScanner(detection_callback=discovered):
                    await stop.wait()
            except Exception as exc:
                hub.set_dongle(f"BlueZ unavailable: {exc}")
                try:
                    await asyncio.wait_for(stop.wait(), 5)
                except TimeoutError:
                    pass
    finally:
        hub.on_link_release = None
        tasks = list(sessions.values())
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
