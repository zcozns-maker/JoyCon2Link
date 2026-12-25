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


def test_motion_loss_does_not_recreate_virtual_targets():
    from unittest.mock import Mock
    from joycon2link.output.vigem import VirtualPads

    h = setup_hub()
    pads = VirtualPads("xbox360", factory=lambda key: [("dummy", Mock())])
    try:
        pads.sync(None, h.extra_pads())
        original = {key: group[0][1] for key, group in pads._devices.items()}
        h.take_pad_reset()
        for available in (False, True, False, True):
            h.on_hid_sample(THIRD, model=Model.PRO, kind="generic", buttons=4,
                            left=(0., 0.), right=(0., 0.), battery_mv=None,
                            motion=MotionSample((0., 0., 1.), 0., 0., 0.) if available else None,
                            motion_available=available, host_time=100.)
            assert h.addresses_for_slot(2) == ([THIRD] if available else [])
            assert h.addresses_for_slot(3) == [FOURTH]
            assert tuple(h.extra_pads()) == KEYS
            assert not h.take_pad_reset()
            pads.reconcile_layout(None, h.extra_pads())
            pads.sync(None, h.extra_pads())
            for key, target in original.items():
                assert pads._devices[key][0][1] is target
                target.unplug.assert_not_called()
        h.cfg.player_layout = "r_p1"
        h._publish(100.)
        assert h.take_pad_reset()
        assert tuple(h.extra_pads()) == (RIGHT, LEFT, THIRD, FOURTH)
    finally:
        pads.close()


def test_mapped_triggers_survive_four_player_dsu_round_trip():
    from joycon2link.dsu.codec import BTN_L2, BTN_R2, decode_pad, encode_pad
    from joycon2link.input import sdl

    h = setup_hub()
    pressed = [button == sdl.Button.UP for button in sdl.KEYS]
    for lt, rt in ((0, 32767), (11468, 11469), (16384, 8192), (32767, 0)):
        buttons, left, right, travel = sdl.decode(pressed, [0]*4 + [lt, rt], 0.)
        h.on_hid_sample(FOURTH, model=Model.PRO, kind="generic", buttons=buttons,
                        left=left, right=right, triggers=travel, battery_mv=None,
                        motion=MotionSample((0., 0., 1.), 0., 0., 0.), host_time=100.)
        _, _, samples = h.take_output()
        expected = (round(rt * 255 / 32767), round(lt * 255 / 32767))
        assert samples[3].analog_dpad == (0, 0, 0, 255)
        assert samples[3].analog_face[-2:] == expected
        assert bool(samples[3].buttons1 & BTN_R2) == (rt > 11468)
        assert bool(samples[3].buttons1 & BTN_L2) == (lt > 11468)
        for slot in range(4):
            frame = decode_pad(encode_pad(42, samples[slot]))
            assert frame.analog_face == samples[slot].analog_face
            assert frame.analog_dpad == samples[slot].analog_dpad
            assert frame.analog_face[-2:] == (expected if slot == 3 else (0, 0))


def test_reverse_motion_recovery_keeps_rumble_and_player_order():
    h = setup_hub()
    h.take_pad_reset()
    for key, available in ((THIRD, False), (FOURTH, False), (FOURTH, True), (THIRD, True)):
        h.on_hid_sample(key, model=Model.PRO, kind="generic", buttons=0,
                        left=(0., 0.), right=(0., 0.), battery_mv=None,
                        motion=MotionSample((0., 0., 1.), 0., 0., 0.) if available else None,
                        motion_available=available, host_time=100.)
        assert tuple(h.extra_pads()) == KEYS
        assert not h.take_pad_reset()
        assert h.addresses_for_slot(KEYS.index(key)) == ([key] if available else [])
    for slot, key in enumerate(KEYS):
        assert h.addresses_for_slot(slot) == [key]
        h.apply_rumble(slot, 0, 100 + slot)
    for slot, key in enumerate(KEYS):
        assert [v for k, v in h.drain_feedback(key) if k == "rumble"] == [100 + slot]


def test_motion_recovery_does_not_displace_a_new_slot_owner():
    h = setup_hub()
    h.on_hid_sample(THIRD, model=Model.PRO, kind="generic", buttons=0,
                    left=(0., 0.), right=(0., 0.), battery_mv=None,
                    motion=None, motion_available=False, host_time=100.)
    pad(h, "hid:new", 4)
    assert h.addresses_for_slot(2) == ["hid:new"]
    h.on_hid_sample(THIRD, model=Model.PRO, kind="generic", buttons=0,
                    left=(0., 0.), right=(0., 0.), battery_mv=None,
                    motion=MotionSample((0., 0., 1.), 0., 0., 0.),
                    motion_available=True, host_time=100.)
    assert [h.addresses_for_slot(i) for i in range(5)] == [
        [LEFT], [RIGHT], ["hid:new"], [FOURTH], [THIRD]]
