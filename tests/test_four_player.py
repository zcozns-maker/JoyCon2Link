"""Mixed Bluetooth, USB, HID and SDL inputs through the Desktop hub."""
import pytest
from joycon2link.hub import Hub
from joycon2link.config import AppConfig
from joycon2link.protocol.ids import Model
from joycon2link.protocol.motion import MotionSample

LEFT, RIGHT = "02:00:00:00:00:01", "02:00:00:00:00:02"
THIRD, FOURTH = "hid:test", "sdl:test"
KEYS = (LEFT, RIGHT, THIRD, FOURTH)


def pad(hub, key, mask):
    hub.on_hid_sample(key, model=Model.PRO, kind="generic", buttons=mask,
                      left=(0., 0.), right=(0., 0.),
                      motion=MotionSample((0., 0., 1.), 0., 0., 0.),
                      battery_mv=None, host_time=100.)


def setup_hub(joined=False):
    cfg = AppConfig()
    if not joined:
        cfg.modes = {LEFT: "sideways", RIGHT: "sideways"}
        cfg.player_layout = "l_p1"
    hub = Hub(cfg)
    hub.clock = lambda: 100.
    for addr, model, source in ((LEFT, Model.LEFT, "bluez"), (RIGHT, Model.RIGHT, "usb")):
        hub.attach(addr, model, interval_ms=7.5, latency=0, supervision_ms=2000,
                   dle_tx_octets=251, mtu=247, source=source)
        hub.on_report(addr, bytes(64), host_time=100.)
    pad(hub, THIRD, 4)
    pad(hub, FOURTH, 8)
    for key in KEYS:
        hub.drain_feedback(key)
    return hub


@pytest.mark.parametrize("lost", KEYS)
def test_keep_other_players_on_disconnect(lost):
    h = setup_hub()
    assert [h.addresses_for_slot(i) for i in range(4)] == [[k] for k in KEYS]
    h.detach(lost, "test disconnect")
    for i, key in enumerate(KEYS):
        assert h.addresses_for_slot(i) == ([] if key == lost else [key])
        h.apply_rumble(i, 0, 100+i)
    for i, key in enumerate(KEYS):
        got = [v for kind, v in h.drain_feedback(key) if kind == "rumble"]
        assert got == ([] if key == lost else [100+i])
    if lost in (THIRD, FOURTH):
        pad(h, lost, 4)
        assert [h.addresses_for_slot(i) for i in range(4)] == [[k] for k in KEYS]


def test_separate_pad_does_not_rumble_joined_hands():
    h = setup_hub(joined=True)
    assert h.combined_active
    h.apply_rumble(h.controllers[THIRD].dsu_slot, 0, 180)
    assert ("rumble", 180) in h.drain_feedback(THIRD)
    for key in (LEFT, RIGHT, FOURTH):
        assert not any(k == "rumble" for k, _ in h.drain_feedback(key))


def test_user_layout_change_overrides_previous_slots():
    h = setup_hub()
    h.cfg.player_layout = "r_p1"
    h._publish(100.)
    assert [h.controllers[k].dsu_slot for k in KEYS] == [1, 0, 2, 3]
    h.cfg.pro_slot = 5
    h._publish(100.)
    assert [h.controllers[k].dsu_slot for k in KEYS] == [1, 0, 5, 2]


def test_fast_reconnect_drops_old_press_and_feedback_only_for_that_pad():
    h = setup_hub()
    for lost, other in ((THIRD, FOURTH), (FOURTH, THIRD)):
        pad(h, lost, 8)
        pad(h, other, 4)
        assert h.extra_pads()[lost].a
        h.apply_rumble(h.controllers[lost].dsu_slot, 0, 177)
        h.apply_rumble(h.controllers[other].dsu_slot, 0, 99)
        h.detach(lost, "reader handoff")
        pad(h, lost, 0)  # Same timestamp, inside the 34 ms tap extension.
        assert not h.extra_pads()[lost].pressed_names()
        assert h.extra_pads()[other].b
        assert [h.addresses_for_slot(i) for i in range(4)] == [[key] for key in KEYS]
        assert not any(k == "rumble" for k, _ in h.drain_feedback(lost))
        assert ("rumble", 99) in h.drain_feedback(other)


def test_motion_dropout_preserves_other_three_players_and_live_buttons():
    h = setup_hub()
    assert h.viewer_frame(FOURTH)["motion"] is not None
    h.on_hid_sample(FOURTH, model=Model.PRO, kind="generic", buttons=4,
                    left=(.5, 0.), right=(0., 0.), motion=None,
                    motion_available=False, battery_mv=None, host_time=100.01)
    frame = h.viewer_frame(FOURTH)
    assert frame["motion"] is None
    assert frame["physical_buttons"] == 4 and frame["left_stick"] == (.5, 0.)
    live = h.controllers[FOURTH]
    assert live.raw_gyro_dps is None and live.wire_accel is None
    assert live.dsu_slot is None
    assert [h.addresses_for_slot(i) for i in range(3)] == [[k] for k in KEYS[:3]]
    assert h.viewer_frame(THIRD)["motion"] is not None
    h.on_hid_sample(FOURTH, model=Model.PRO, kind="generic", buttons=0,
                    left=(0., 0.), right=(0., 0.), battery_mv=None, host_time=100.02,
                    motion_available=True, motion=MotionSample((0., 0., 1.), 20., 0., 0.))
    assert h.viewer_frame(FOURTH)["motion"]["pitch"] == 20.
    assert [h.addresses_for_slot(i) for i in range(4)] == [[k] for k in KEYS]
