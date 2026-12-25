from unittest.mock import Mock
from joycon2link.input.grip_usb import GripWatcher
from joycon2link.protocol.ids import Model


def test_read_only_grip_does_not_start_output_or_change_report_type():
    hub = Mock()
    hub.cfg.usb_grip = True
    watcher = GripWatcher(hub, read_only=True)
    watcher.bulk = Mock()
    watcher._maybe_switch = Mock()
    watcher._rumble_loop = Mock()
    hid = Mock()
    device = hid.device.return_value

    def sample(*args):
        watcher.stop_event.set()
        return [7, 1, 0, 8, 0, 0, 0, 0, 0]

    device.read.side_effect = sample
    watcher.read(hid, Model.LEFT, b"test")
    hub.attach.assert_called_once()
    hub.on_report.assert_called_once()
    hub.detach.assert_called_once()
    watcher._maybe_switch.assert_not_called()
    watcher._rumble_loop.assert_not_called()
    device.write.assert_not_called()
    device.close.assert_called_once()
