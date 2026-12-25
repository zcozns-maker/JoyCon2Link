"""System Bluetooth via BlueZ. Never claim the Linux host adapter or overwrite bonds."""
import asyncio
import logging

from joycon2link.protocol.advertise import parse_manufacturer
from joycon2link.protocol.commands import (assert_no_pairing_write, enable_grip_buttons,
                                           player_leds, session_writes)
from joycon2link.protocol.ids import (CHAR_INPUT, CHAR_COMMAND, Model, NINTENDO_COMPANY_ID,
                                     vibration_uuid)
from joycon2link.ble.vibration import BleRumble, REFRESH_S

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
    motor = BleRumble(model, lambda packet: send(vib, packet), lambda: client.is_connected,
                      lambda: hub.direct_rumble_frame(address))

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
                    elif kind == "rumble" and not motor.direct and client.services.get_characteristic(vib):
                        await motor.refresh(value)
                        refreshed = True
                except Exception as exc:
                    log.info("Optional BlueZ feedback unavailable: %s", exc)
            if not refreshed and motor.active and client.is_connected and not stop.is_set():
                await motor.refresh()
            await asyncio.sleep(REFRESH_S if motor.active else .02)
    finally:
        accepting = False
        try:
            await motor.close()
        finally:
            hub.detach(address, "BlueZ session ended")


def _blocked(hub, stop, address, model):
    return (stop.is_set() or hub.link_paused(address) or hub.usb_scan_pending()
            or hub.usb_blocks_ble(model))


async def _connect_hand(factory, gate, device, address, model, cfg, hub, stop):
    client = None
    try:
        async with gate:
            # A grip may have appeared while another hand was connecting.
            if _blocked(hub, stop, address, model):
                return
            client = factory(device, timeout=12)
            await client.connect()
        # USB enumeration can also race the connection itself.
        if not _blocked(hub, stop, address, model):
            await session(client, model, cfg, hub, stop)
    except Exception as exc:
        hub.note(f"BlueZ {model.label}: {exc}")
    finally:
        if client is not None:
            try:
                await asyncio.wait_for(client.disconnect(), 4)
            except Exception:
                log.debug("BlueZ disconnect failed", exc_info=True)


async def run_bluez(cfg, hub, stop):
    from bleak import BleakClient, BleakScanner
    loop = asyncio.get_running_loop()
    sessions, next_try = {}, {}
    gate = asyncio.Lock()
    hub.dedicated = False
    hub.set_dongle("BlueZ • timing controlled by Linux")
    hub.note("Hold SYNC to connect. Linux Bluetooth does not take over console pairing.")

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
        if model is None or _blocked(hub, stop, address, model):
            return
        if not hub.idle_reconnect_allowed(address, sync=sync, advertisement=True):
            return
        task = sessions[address] = asyncio.create_task(
            _connect_hand(BleakClient, gate, device, address, model, cfg, hub, stop)
        )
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
