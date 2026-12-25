"""Geometry shared by the flat and perspective controller views."""
import math

from joycon2link.ui.view_model import IDENTITY, rotate_vec, step_attitude, view_state


def test_opposite_gravity_corrects_around_a_perpendicular_axis():
    gravity = (0., -1., 0.)
    half = math.sqrt(.5)
    for start in (IDENTITY, (half, 0., 0., half), (half, half, 0., 0.)):
        target = tuple(-v for v in rotate_vec(start, gravity))
        result = step_attitude(start, None, target, .016, accel_blend=1.)
        assert math.dist(rotate_vec(result, gravity), target) < 1e-6


def test_invalid_axes_do_not_pin_sticks_or_poison_future_frames():
    for invalid in (math.nan, math.inf, -math.inf):
        frame = view_state({"left_stick": (invalid, .5), "triggers": (.25, invalid)})
        assert frame.left.x == 0. and frame.left.y == .5
        assert frame.trigger_l == .25 and frame.trigger_r == 0.
        assert step_attitude(IDENTITY, (invalid, 0., 0.), None, .016) == IDENTITY
        gyro = (30., 0., 0.)
        expected = step_attitude(IDENTITY, gyro, None, .016)
        assert step_attitude(IDENTITY, gyro, (0., invalid, 0.), .016) == expected


def test_product_ids_do_not_select_another_vendors_geometry():
    from joycon2link.ui.view_model import drawing_kind

    for pid in (0x05c4, 0x0ce6):
        pad = {"model": "pro", "kind": "generic", "vendor": 0x1234, "product": pid}
        assert drawing_kind(pad) == "pro"
        for vid in (0, 0x054c):
            assert drawing_kind(dict(pad, vendor=vid)) == ("ds4" if pid == 0x05c4 else "dualsense")


def test_invalid_touch_points_do_not_escape_the_touchpad():
    points = [(0., 1.), (math.nan, .5), (1., 1.5), (None, .5), (-.2, .1), (.3, .4)]
    assert view_state({"touches": points}).touches == ((0., 1.), (.3, .4))


def test_diagonal_stick_travel_is_limited_only_for_drawing():
    for x, y in ((1., 1.), (-1., .8), (0., -1.), (.3, -.4), (0., 0.)):
        stick = view_state({"left_stick": (x, y)}).left
        assert (stick.x, stick.y) == (x, y)
        dx, dy = stick.offset(7.)
        assert math.isclose(math.hypot(dx, dy), 7 * min(1., math.hypot(x, y)))
        assert math.isclose(dx*y, dy*x, abs_tol=1e-9)


def test_stick_highlight_tracks_mapped_deadzone_boundary():
    from joycon2link.input.sdl import stick

    for dead, x, y in ((0., 0, 0), (.5, 181, 16383), (.5, 0, 16384), (.5, 182, 16383)):
        raw = (x / 32768., -y / 32768.)
        frame = view_state({"left_stick": raw, "right_stick": raw, "deadzone": dead})
        for cap in (frame.left, frame.right):
            assert cap.in_deadzone == (stick(x, y, dead) == (0., 0.))
