"""Deterministic two-player replay through Desktop's real routing and report code."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from joycon2link.config import AppConfig
from joycon2link.hub import Hub
from joycon2link.input.routes import owner
from joycon2link.protocol.ids import Model


def run(rounds=64):
    if not 1 <= rounds <= 10000:
        raise ValueError("Choose 1 to 10000 cycles")
    left, right = "02:00:00:00:00:01", "02:00:00:00:00:02"
    cfg = AppConfig()
    cfg.player_layout = "l_p1"
    cfg.sdl_enabled = True
    cfg.modes = {left: "sideways", right: "sideways"}
    hub = Hub(cfg)
    now = 100.0
    hub.clock = lambda: now

    def attach(addr, model):
        hub.attach(addr, model, interval_ms=7.5, latency=0, supervision_ms=2000,
                   dle_tx_octets=251, mtu=247, source="bluez")

    def send(addr, buttons, mv):
        packet = bytearray(64)
        packet[:4] = cycle.to_bytes(4, "little")
        packet[4:8] = buttons.to_bytes(4, "little")
        packet[31:33] = mv.to_bytes(2, "little")
        hub.on_report(addr, bytes(packet), host_time=now)

    attach(right, Model.RIGHT)
    for cycle in range(rounds):
        now += .1
        attach(left, Model.LEFT)
        send(left, 0x20000, 3250)
        send(right, 8, 4100)
        a, b = hub.controllers[left], hub.controllers[right]
        if (a.dsu_slot, b.dsu_slot, a.battery_mv, b.battery_mv) != (0, 1, 3250, 4100):
            raise RuntimeError(f"Slot or battery mismatch at cycle {cycle}")
        try:
            hub.on_report(left, bytes(cycle % 8), host_time=now)
        except ValueError:
            pass
        else:
            raise RuntimeError("Truncated report accepted")
        if (a.last_buttons, b.last_buttons) != (0x20000, 8):
            raise RuntimeError("Player inputs crossed or corrupted")
        hub.detach(left, "simulated drop")
        send(left, 1, 4000)
        if a.connected or a.last_buttons == 1 or not b.connected:
            raise RuntimeError("Late packet or drop leaked across players")
    for pid, route in ((0x11ff, "blocked"), (0x1102, "sdl")):
        if owner(cfg, 0x28de, pid, "pad") != route:
            raise RuntimeError("Unexpected Steam route")
    return {"cycles": rounds, "players": 2, "truncated": rounds, "late": rounds, "routes": 2}


if __name__ == "__main__":
    print(json.dumps(run()))
