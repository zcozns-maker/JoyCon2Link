"""Per-peer policies only for connections the dedicated radio controls."""
from hashlib import sha256

SPEEDS = {"performance": 7.5, "11.25": 11.25, "15": 15., "30": 30.}


def peer_key(adapter: str, address: str) -> str:
    name = adapter.strip().lower() + "|" + address.upper().removesuffix("/P").removesuffix("/R")
    return sha256(name.encode()).hexdigest()


def targets(cfg, adapter: str, address: str, default_ms: float) -> tuple[float, ...]:
    mode = cfg.speed_profiles.get(peer_key(adapter, address), "auto")
    first = SPEEDS.get(mode, default_ms)
    # Explicit slower profiles must not silently retry at a faster rate.
    return tuple(dict.fromkeys([first, *(x for x in cfg.interval_fallbacks_ms
                                         if x >= 7.5 and (mode == "auto" or x > first))]))
