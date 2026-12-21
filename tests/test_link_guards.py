"""One controller, one connect guard, whatever address form the radio heard."""

from __future__ import annotations

from joycon2link.ble.address import guard_key
from joycon2link.hub import Hub
from joycon2link.config import AppConfig
from joycon2link.protocol.ids import Model


def test_both_address_forms_collapse_to_one_key():
    public = "02:00:00:00:00:ab/p"
    random = "02:00:00:00:00:ab/r"
    bare = "02:00:00:00:00:ab"
    assert guard_key(public) == guard_key(random) == guard_key(bare) == "02:00:00:00:00:ab"
    assert guard_key("02:00:00:00:00:AB/P") == "02:00:00:00:00:ab"


def test_a_live_session_is_visible_under_either_address_form():
    hub = Hub(AppConfig())
    hub.attach(
        "02:00:00:00:00:ab/p",
        Model.LEFT,
        interval_ms=7.5,
        latency=0,
        supervision_ms=2000,
        dle_tx_octets=251,
        mtu=247,
    )

    def live_session(address: str):
        key = guard_key(address)
        for live in hub.controllers.values():
            if live.connected and guard_key(live.address) == key:
                return live
        return None

    assert live_session("02:00:00:00:00:ab/r") is not None
    assert live_session("02:00:00:00:00:ab/r").address == "02:00:00:00:00:ab/p"
    assert live_session("02:00:00:00:00:cd/r") is None


def test_guard_dict_allows_one_loop_per_hand_only():
    from joycon2link.ble.radio import guard_conflict

    busy: dict[str, str] = {}
    busy[guard_key("02:00:00:00:00:ab/p")] = "02:00:00:00:00:ab/p"
    # The same left hand under its random form is refused.
    assert guard_conflict(busy, "02:00:00:00:00:ab/r") == "02:00:00:00:00:ab/p"
    # The right hand is a different controller and may connect.
    assert guard_conflict(busy, "02:00:00:00:00:cd/r") is None


def test_a_powered_off_hand_retires_its_guard():
    from joycon2link.ble.radio import MAX_CONNECT_FAILURES, should_retire

    assert not should_retire(0)
    assert not should_retire(MAX_CONNECT_FAILURES - 1)
    assert should_retire(MAX_CONNECT_FAILURES)
    assert should_retire(3, limit=3)



def test_second_controller_gets_a_looser_interval():
    from joycon2link.ble.radio import dual_interval

    assert dual_interval(0, 7.5, 15.0) == 7.5
    assert dual_interval(1, 7.5, 15.0) == 15.0
    assert dual_interval(2, 7.5, 15.0) == 15.0
    assert dual_interval(1, 7.5, 0) == 7.5
