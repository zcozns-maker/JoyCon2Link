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
