"""Process entry: DSU server, virtual pad, and the BLE radio."""

from __future__ import annotations

import asyncio
import errno
import logging
import sys
import threading

from joycon2link.config import AppConfig, bundle_root, load_config
from joycon2link.dsu.server import DsuServer
from joycon2link.hub import Hub
from joycon2link.output.lichii_direct import LichiiDirect
from joycon2link.output.vigem import VirtualPads
from joycon2link.ui.status import format_status

log = logging.getLogger(__name__)


def configure_logging(cfg: AppConfig) -> None:
    from joycon2link.ui.console_window import configure_process_logging, set_console_visible

    path = bundle_root() / cfg.log_path
    configure_process_logging(path)
    if cfg.show_console:
        set_console_visible(True)


class LayoutFeedback(asyncio.DatagramProtocol):
    def __init__(self, hub):
        self.hub = hub
        self.last = -1.0

    def datagram_received(self, data, addr):
        if addr[0] != "127.0.0.1" or data not in (b"J2LF\x01\x00", b"J2LF\x01\x01"):
            return
        now = self.hub.clock()
        if now - self.last < 0.15:
            return
        self.last = now
        for info in self.hub.snapshot().controllers:
            if not info["connected"] or info["model"] not in ("left", "right"):
                continue
            address = info["address"]
            self.hub._feedback_one(address, "led", 15)
            self.hub._feedback_one(address, "rumble", "mouse_toggle")
            self.hub._feedback_one(address, "led", 3 if data[-1] and info["model"] == "right" else 1)


async def _start_dsu(cfg: AppConfig, hub: Hub) -> DsuServer | None:
    """Leave another motion server alone and keep the other UCL outputs available."""
    hub.dsu_endpoint = ""
    if not cfg.dsu_enable:
        hub.set_dsu("disabled")
        return None
    server = DsuServer(cfg.dsu_host, cfg.dsu_port, server_id=0x4A43324C, on_rumble=hub.apply_rumble)
    try:
        port = await server.start()
    except (OSError, OverflowError) as exc:
        server.close()
        busy = getattr(exc, "errno", None) == errno.EADDRINUSE or getattr(exc, "winerror", None) == 10048
        problem = f"port {cfg.dsu_port} in use" if busy else f"cannot bind {cfg.dsu_host}:{cfg.dsu_port}"
        message = f"DSU offline ({problem}). Check the DSU address and port, then restart UCL."
        log.warning("%s %s", message, exc)
        hub.set_dsu(message)
        hub.note(message)
        return None
    hub.dsu_endpoint = f"{cfg.dsu_host}:{port}"
    hub.set_dsu(f"{hub.dsu_endpoint}  no live players")
    return server


async def _serve(cfg: AppConfig, hub: Hub, stop: asyncio.Event) -> None:
    from joycon2link.output.direct_live import DirectRouter
    from joycon2link.output.focus import FocusHandoff
    from joycon2link.output.steam_watch import SteamWatch, steam_running

    # Direct output, the Xbox pad gate, the Steam watch and the focus hand-off
    # are re-planned live whenever Direct is turned on or off (no restart).
    router = DirectRouter(hub, steam_factory=lambda: SteamWatch().start(),
                          focus_factory=lambda steam: FocusHandoff(steam=steam))
    router.refresh()
    # The pad gate (router.pads_allowed) keeps the pad idle when Direct wants it
    # off, so the pad kind no longer depends on Direct at start-up.
    pads = VirtualPads(cfg.virtual, on_vibration=hub.apply_pad_rumble)

    from joycon2link.input.hidhide_auto import HidHideManager

    cloak = HidHideManager(cfg, steam=steam_running)
    hub.cloak = cloak
    hub.on_grip_enumerated = cloak.schedule_apply
    threading.Thread(target=cloak.startup, daemon=True, name="HidHide").start()
    server = await _start_dsu(cfg, hub)

    # Wake on new input instead of polling. A 1 ms asyncio.sleep loop on the
    # Windows Proactor loop starves Bumble's USB thread callbacks.
    wake = asyncio.Event()
    loop = asyncio.get_running_loop()
    feedback_box: dict[str, object] = {"transport": None}

    async def sync_feedback() -> None:
        transport = feedback_box["transport"]
        feedback_enabled = (router.direct_active and getattr(hub.direct, "target", None) == "Lichii"
                            and not hub.direct_source)
        if feedback_enabled and transport is None:
            try:
                feedback_box["transport"], _ = await loop.create_datagram_endpoint(
                    lambda: LayoutFeedback(hub), local_addr=("127.0.0.1", 26772))
            except OSError as exc:
                log.warning("Layout feedback unavailable: %s", exc)
        elif not feedback_enabled and transport is not None:
            transport.close()  # type: ignore[attr-defined]
            feedback_box["transport"] = None

    await sync_feedback()
    hub.on_output = lambda: loop.call_soon_threadsafe(wake.set)

    pushed = {"slots": 0}

    async def pump() -> None:
        last = -1
        direct_revision = hub.direct_generation
        while not stop.is_set():
            try:
                await asyncio.wait_for(wake.wait(), 0.25)
            except asyncio.TimeoutError:
                pass
            wake.clear()
            try:
                if router.refresh() or direct_revision != hub.direct_generation:
                    direct_revision = hub.direct_generation
                    await sync_feedback()
                    last = -1  # re-sync the pads under the new plan
                generation, state, samples = hub.take_output()
                if generation != last:
                    last = generation
                    try:
                        layout_changed = hub.take_pad_reset()
                        combined, devices = hub.gamepad_targets()
                        if layout_changed:
                            pads.reconcile_layout(combined, devices)
                        focus = router.focus
                        if focus is not None:
                            focus.poll()
                            combined, devices = focus.filter_targets(combined, devices)
                        if not router.pads_allowed():
                            combined, devices = None, {}
                        pads.sync(combined, devices, reasons=hub.pad_reasons(), kinds=hub.virtual_plan())
                        del state
                    except Exception as exc:
                        hub.note(f"virtual pad update failed: {exc}")
                    if server is not None:
                        server.publish(samples)
                        if samples and len(samples) != pushed["slots"]:
                            log.info("dsu: publishing %d motion slot(s)", len(samples))
                        if not samples and pushed["slots"]:
                            log.info("dsu: no motion slots to publish")
                        pushed["slots"] = len(samples)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                # A pump that dies silently leaves the pads working but the DSU
                # server mute, which looks like "motion stopped".
                log.exception("output pump failed: %s", exc)
                await asyncio.sleep(0.05)

    async def poll_idle() -> None:
        while not stop.is_set():
            await asyncio.sleep(0.5)
            try:
                hub.poll_idle()
            except Exception:
                log.exception("Idle check failed, will retry")
                await asyncio.sleep(2)

    idle_task = asyncio.create_task(poll_idle())
    pump_task = asyncio.create_task(pump())
    pump_task.add_done_callback(lambda _: idle_task.cancel())

    def report_pump(task: asyncio.Task) -> None:
        if not task.cancelled() and task.exception() is not None:
            log.error("output pump stopped: %s", task.exception())

    pump_task.add_done_callback(report_pump)
    from joycon2link.input.hid_watch import HidWatcher

    watcher = HidWatcher(cfg, hub)
    watcher.start()
    from joycon2link.input.grip_usb import GripWatcher
    grip_usb = GripWatcher(hub, read_only=sys.platform == "linux")
    hub.usb_rescan = grip_usb.rescan
    if sys.platform in {"win32", "linux"}:
        grip_usb.start()

    async def radio() -> None:
        if sys.platform == "linux" and cfg.backend in {"auto", "winrt"}:
            from joycon2link.ble.bluez import run_bluez
            await run_bluez(cfg, hub, stop)
            return
        if cfg.backend in {"auto", "bumble"}:
            from joycon2link.ble.radio import run_radio

            if cfg.backend == "bumble":
                await run_radio(cfg, hub, stop)
                return
            from joycon2link.ble.dongles import DongleSelectionError, choose_dongle
            from joycon2link.ble.radio import enumerate_usb

            try:
                devices = await asyncio.to_thread(enumerate_usb)
                choose_dongle(devices)
            except DongleSelectionError:
                hub.note("Auto: no supported dedicated adapter found. Trying Windows Bluetooth.")
            except (ImportError, OSError):
                log.exception("Auto: could not enumerate dedicated adapters")
            else:
                try:
                    await run_radio(cfg, hub, stop)
                    return
                except Exception:
                    if stop.is_set():
                        return
                    log.exception("Auto: dedicated adapter unavailable")
                    hub.note("Auto: dedicated adapter did not start. Trying Windows Bluetooth.")
        hub.dedicated = False
        if cfg.backend in {"auto", "winrt"}:
            from joycon2link.ble.winrt_radio import run_winrt_radio

            try:
                await run_winrt_radio(cfg, hub, stop)
                return
            except Exception:
                log.exception("Windows Bluetooth unavailable")
                hub.set_dongle("Windows Bluetooth unavailable")
                hub.set_banner("Open Setup to select a different Bluetooth connection.")
                await stop.wait()
        else:
            hub.set_dongle("USB grip and gamepads. Bluetooth scanning is off.")
            hub.note("Pair DualShock, Pro, and other pads in Windows Settings.")
            await stop.wait()

    try:
        await radio()
    finally:
        if feedback_box["transport"] is not None:
            feedback_box["transport"].close()  # type: ignore[attr-defined]
        hub.usb_rescan = None
        if sys.platform in {"win32", "linux"}:
            grip_usb.stop()
        watcher.stop()
        stop.set()
        pump_task.cancel()
        idle_task.cancel()
        await asyncio.gather(pump_task, idle_task, return_exceptions=True)
        hub.release_mouse_buttons()
        pads.close()
        router.close()
        hub.on_grip_enumerated = None
        await asyncio.to_thread(cloak.shutdown)
        if server is not None:
            server.close()


async def console_main(cfg: AppConfig, hub: Hub) -> None:
    stop = asyncio.Event()

    async def printer() -> None:
        while not stop.is_set():
            text = format_status(hub.snapshot())
            sys.stdout.write("\x1b[H\x1b[2J" + text + "\n")
            sys.stdout.flush()
            await asyncio.sleep(0.25)

    printer_task = asyncio.create_task(printer())
    try:
        await _serve(cfg, hub, stop)
    except asyncio.CancelledError:
        raise
    except KeyboardInterrupt:
        stop.set()
    finally:
        stop.set()
        printer_task.cancel()


def run(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    from joycon2link.ui.restart import take_wait_flag, wait_for_exit

    previous = take_wait_flag(argv)
    if previous is not None:
        # Restarted from the window: let the old process release the radio and mutex.
        wait_for_exit(previous)
    config_path = None
    if "--config" in argv:
        index = argv.index("--config")
        config_path = argv[index + 1]
        del argv[index : index + 2]
    from pathlib import Path

    import os
    if sys.platform == "linux":
        import fcntl
        data_root = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "joycon2link"
        data_root.mkdir(parents=True, exist_ok=True)
        config_path = config_path or data_root / "joycon2link.toml"
        instance_lock = (data_root / "instance.lock").open("a")
        try:
            fcntl.flock(instance_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 1
    if sys.platform == "win32" and not any(x in argv for x in ("--help", "-h", "--list-usb")):
        from joycon2link.devices import windows_profile
        from joycon2link.config import resource_root
        cfg = windows_profile(Path(os.environ["LOCALAPPDATA"]), bundle_root(), resource_root(), config_path)
    else:
        cfg = load_config(Path(config_path) if config_path else None)
    if sys.platform == "linux":
        cfg.config_path = Path(config_path)
        cfg.log_path = str(data_root / "joycon2link.log")
        cfg.close_to_tray = cfg.minimize_to_tray = cfg.start_minimized = False
        if not os.access("/dev/uinput", os.W_OK):
            cfg.virtual = "none"

    # Arm the fault log before anything heavy is imported. A native crash in the
    # BLE/USB layer otherwise kills the process with the text log stopping
    # mid-line and nothing written to say where it died.
    from joycon2link.diag import crashlog

    configured = getattr(cfg, "fault_log", True)
    if configured:
        crashlog.install(bundle_root() / cfg.log_path)

    configure_logging(cfg)
    if crashlog.is_armed():
        log.info("fault log armed; a native crash will dump stacks beside the log")

    if "--help" in argv or "-h" in argv:
        print(
            "UCL (Universal Controller Link)\n"
            "  python -m joycon2link              window and system tray\n"
            "  python -m joycon2link --minimized  start in the tray\n"
            "  python -m joycon2link --console    text UI, no window\n"
            "  python -m joycon2link --list-usb   WinUSB devices this process can see\n"
            "  python -m joycon2link --config joycon2link.toml\n"
        )
        return 0

    if "--list-usb" in argv:
        from joycon2link.ble.radio import format_usb_listing

        print(format_usb_listing())
        return 0

    if sys.platform == "win32":
        import ctypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = ctypes.c_void_p
        kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        # Process lifetime. Windows releases the handle even on a crash.
        handle = kernel.CreateMutexW(None, False, r"Local\JoyCon2Link.Radio")
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        if ctypes.get_last_error() == 183:
            ctypes.windll.user32.MessageBoxW(None, "UCL or JoyCon2Link is already running. Open it from the system tray.",
                                            "UCL", 0x40)
            return 0
    hub = Hub(cfg)

    def start_direct_output() -> None:
        if "--lichii-direct" in argv or cfg.lichii_direct:
            # The same path the wizard and Settings use to turn Direct on live.
            hub.set_direct_enabled(True)
    if sys.platform == "win32":
        from joycon2link.output.win_mouse import SendInputMouse

        hub.mouse_sink = SendInputMouse()
    # The window is the default. --console is the text UI, for a build machine
    # with no display and for anyone who prefers it.
    if "--console" in argv:
        start_direct_output()
        try:
            asyncio.run(console_main(cfg, hub))
        except KeyboardInterrupt:
            return 0
        return 0

    stop = threading.Event()

    def thread_main() -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        aio_stop = asyncio.Event()

        async def watch() -> None:
            while not stop.is_set():
                await asyncio.sleep(0.05)
            aio_stop.set()

        async def both() -> None:
            watcher = asyncio.create_task(watch())
            try:
                await _serve(cfg, hub, aio_stop)
            finally:
                watcher.cancel()

        try:
            loop.run_until_complete(both())
        except Exception:
            log.exception("radio stopped")
            hub.note("radio stopped; see joycon2link.log")
        finally:
            loop.close()

    worker = threading.Thread(target=thread_main, name="joycon2link", daemon=True)

    def start_worker() -> None:
        start_direct_output()
        worker.start()
    try:
        from joycon2link.ui.gui import run_gui

        run_gui(
            hub,
            stop,
            start_worker=start_worker,
            start_minimized="--minimized" in argv,
            skip_setup=sys.platform == "linux" or "--skip-setup" in argv or "--console" in argv,
        )
    except Exception as exc:
        log.exception("window failed")
        print(f"Window failed ({exc}). Run again with --console.", file=sys.stderr)
        stop.set()
        return 1
    stop.set()
    if worker.is_alive():
        worker.join(timeout=6.0)
    return 0
