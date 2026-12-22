"""Plan player reservations without allocating any real virtual controllers."""
from dataclasses import dataclass
from hashlib import sha256


def token(identity):
    if not identity:
        raise ValueError("A stable device identity is required.")
    return sha256(identity.encode()).hexdigest()


@dataclass(frozen=True)
class Roster:
    players: tuple[tuple[str, ...], ...] = ((), (), (), ())

    def __post_init__(self):
        if not 1 <= len(self.players) <= 8:
            raise ValueError("Choose one to eight slots.")
        flat = [key for group in self.players for key in group]
        if any(len(group) > 2 for group in self.players) or len(flat) != len(set(flat)):
            raise ValueError("Assign each device once and up to two hands per player.")

    def set_player(self, index, keys, models):
        if not 0 <= index < len(self.players):
            raise ValueError("Unknown player.")
        if len(keys) == 2 and {models.get(k) for k in keys} != {"left", "right"}:
            raise ValueError("Only opposite Joy-Con hands can be joined.")
        if any(k not in models for k in keys):
            raise ValueError("Refresh connected devices before assigning.")
        slots = list(self.players)
        slots[index] = tuple(keys)
        return Roster(tuple(slots))

    def fill(self, available):
        used = {k for group in self.players for k in group}
        free = iter(sorted(set(available) - used))
        return Roster(tuple(group or tuple(filter(None, (next(free, None),))) for group in self.players))

    def status(self, online):
        return tuple("Open" if not group else "Ready" if all(k in online for k in group)
                     else "Waiting" for group in self.players)
