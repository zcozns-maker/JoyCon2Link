"""Simulated HID handle sharing, writer shutdown and HidHide handoff."""
from queue import Queue
import subprocess
from threading import Event, Thread
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.input import hidhide
from joycon2link.input.hid_watch import HidDevice, HidWatcher, _write_loop
from joycon2link.input.hidhide_auto import HidHideManager
from joycon2link.output.pad import PadState
from joycon2link.output.vigem import VirtualPads


def test_input_only_reader_does_not_open_a_writer():
    watcher = HidWatcher(AppConfig(), Mock(controllers={}))
    device = HidDevice("pad", 0x054c, 0x0ce6, "test", "DualSense")
    hid = Mock()
    reader = hid.device.return_value
    reader.get_report_descriptor.return_value = b""
    reader.read.side_effect = [b"\x31" + bytes(77), OSError()]
    watcher._read_loop(device, hid, Event())
    watcher.hub.on_hid_sample.assert_called_once()
    hid.device.assert_called_once_with()
    reader.write.assert_not_called()
    reader.close.assert_called_once_with()


def test_busy_writer_closes_failed_handle_and_reuses_reader():
    watcher = HidWatcher(AppConfig(), Mock(controllers={}))
    device = HidDevice("pad", 0x057e, 0x2009, "test", "Pro Controller")
    reader, writer, hid = Mock(), Mock(), Mock()
    hid.device.side_effect = [reader, writer]
    reader.get_report_descriptor.return_value = b""
    reader.read.side_effect = OSError()
    writer.open_path.side_effect = OSError("busy")
    watcher._read_loop(device, hid, Event())
    assert hid.device.call_count == 2
    writer.close.assert_called_once_with()
    assert reader.write.call_count == len(watcher.writes) > 0
    reader.close.assert_called_once_with()


def test_writer_discards_pending_output_on_handoff():
    handle = Mock()
    stop = Event()
    outgoing = Mock()

    def stop_before_write(timeout):
        stop.set()
        return b"old"

    outgoing.get.side_effect = stop_before_write
    _write_loop("pad", handle, outgoing, stop)
    handle.write.assert_not_called()


def test_shutdown_waits_for_active_hide_then_restores(tmp_path):
    cfg = AppConfig()
    cfg.hide_joycons = True
    manager = HidHideManager(cfg, platform="win32", elevated=True, cli=True,
                             base=tmp_path, saved=tmp_path / "saved.json")
    applying, resume = Event(), Event()
    calls = []

    def request(action, **kwargs):
        calls.append(action)
        if action == "apply":
            applying.set()
            assert resume.wait(5)
        return True, "OK", []

    manager.request = request
    worker = Thread(target=manager.apply)
    worker.start()
    assert applying.wait(5)
    shutdown = Thread(target=manager.shutdown)
    shutdown.start()
    try:
        assert manager._closing.wait(5)
    finally:
        resume.set()
        worker.join(5)
        shutdown.join(5)
    assert not worker.is_alive() and not shutdown.is_alive()
    manager._reapply()  # A delayed device arrival must not hide the pad again.
    assert not manager.release_vendor(0x2067)
    assert calls == ["apply", "restore"]
    assert not manager.applied


def test_pending_disable_cannot_undo_newer_choice(monkeypatch, tmp_path):
    cfg = AppConfig()
    manager = HidHideManager(cfg, platform="win32", elevated=True, cli=True,
                             base=tmp_path, saved=tmp_path / "saved.json")
    pending = Queue()
    monkeypatch.setattr(Thread, "start", lambda thread: pending.put(thread))
    manager.request = Mock(return_value=(True, "OK", []))
    manager.set_enabled(False)
    manager.set_enabled(True)
    older, latest = pending.get_nowait(), pending.get_nowait()
    latest.run()
    older.run()
    manager.request.assert_called_once_with("apply", restart_new=False)
    assert manager.applied


@pytest.mark.parametrize("enable", [True, False])
def test_failed_visibility_change_stops_and_preserves_setting(monkeypatch, enable):
    cfg = AppConfig()
    cfg.hid_cloak["pad"] = not enable
    hub = Hub(cfg)
    hub.controllers["pad"] = SimpleNamespace(hid_path="test-path")
    monkeypatch.setattr(hidhide, "hidhide_cli", lambda: "test-cli")
    run = Mock(side_effect=subprocess.CalledProcessError(1, "test-cli"))
    monkeypatch.setattr(subprocess, "run", run)
    assert "did not finish" in hub.set_hid_cloak("pad", enable)
    assert cfg.hid_cloak["pad"] == (not enable)
    assert run.call_count == 1 and run.call_args.kwargs["check"]


def test_no_global_cloak_without_a_target(monkeypatch):
    run = Mock()
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(hidhide, "hidhide_cli", lambda: "test-cli")
    for paths in ([], [" "]):
        assert "did not run" in hidhide.hidhide_cloak(paths)
    run.assert_not_called()


def test_appending_and_removing_a_pad_keeps_other_targets_alive():
    pads = VirtualPads("xbox360", factory=lambda key: [("dummy", Mock())])
    combined = PadState()
    active = {"one": PadState()}
    pads.sync(combined, active)
    first, pair = pads._devices["one"][0][1], pads._combined[0][1]
    active["two"] = PadState()
    pads.reconcile_layout(combined, active)
    pads.sync(combined, active)
    second = pads._devices["two"][0][1]
    del active["two"]
    pads.reconcile_layout(combined, active)
    pads.sync(combined, active)
    second.unplug.assert_called_once()
    pair.unplug.assert_not_called()
    first.unplug.assert_not_called()
    assert pads._devices["one"][0][1] is first
    assert pads._combined[0][1] is pair
    assert "two" not in pads._devices and "two" not in pads._seen
    pads.close()


def test_real_player_reorder_still_recreates_in_requested_order():
    pads = VirtualPads("xbox360", factory=lambda key: [("dummy", Mock())])
    pads.sync(None, {"one": PadState(), "two": PadState()})
    first, second = [group[0][1] for group in pads._devices.values()]
    active = {"two": PadState(), "one": PadState()}
    pads.reconcile_layout(None, active)
    pads.sync(None, active)
    first.unplug.assert_called_once()
    second.unplug.assert_called_once()
    assert list(pads._devices) == ["two", "one"]
    pads.close()


def test_shared_reader_discards_pending_output_on_handoff():
    from joycon2link.input.hid_watch import _drain_nowait

    handle, outgoing, stop = Mock(), Mock(), Event()

    def stop_before_write():
        stop.set()
        return b"old"

    outgoing.get_nowait.side_effect = stop_before_write
    _drain_nowait(handle, outgoing, stop)
    handle.write.assert_not_called()


def test_ignore_during_blocking_read_releases_pad_without_publishing():
    watcher = HidWatcher(AppConfig(), Mock(controllers={}))
    device = HidDevice("pad", 0x054c, 0x0ce6, "test", "DualSense")
    hid = Mock()
    reader = hid.device.return_value
    reader.get_report_descriptor.return_value = b""

    def ignore(*args):
        if device.ident in watcher.cfg.ignored_devices:
            raise OSError("unexpected second read")
        watcher.cfg.ignored_devices.add(device.ident)
        return b"\x31" + bytes(77)

    reader.read.side_effect = ignore
    watcher._read_loop(device, hid, Event())
    watcher.hub.record_hid_bytes.assert_not_called()
    watcher.hub.on_hid_sample.assert_not_called()
    reader.read.assert_called_once()
    reader.close.assert_called_once_with()


def test_queued_writes_respect_ignore_before_supervisor_rescan():
    from joycon2link.input.hid_watch import _drain_nowait

    def check(drain):
        queue, handle, stop = Queue(), Mock(), Event()
        queue.put(b"first")
        queue.put(b"second")
        queue.put(None)
        ignored = set()
        handle.write.side_effect = lambda payload: ignored.add("pad")
        args = ("pad",) if drain is _write_loop else ()
        drain(*args, handle, queue, stop, lambda: "pad" in ignored)
        handle.write.assert_called_once_with(b"first")

    check(_write_loop)
    check(_drain_nowait)
