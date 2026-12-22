"""Observe a single input route using snapshots. Never open controllers or set rates."""
from dataclasses import dataclass, field
from joycon2link.protocol.report import Button


def route(row):
    return "SDL3" if row["address"].startswith("sdl:") else row["source"]


def identity(row):
    return row["address"], route(row)


@dataclass
class Trial:
    key: tuple
    started: float
    baseline: int
    vid: int
    pid: int
    online: bool = True
    losses: int = 0
    returns: int = 0
    timeouts: int = 0
    seen: int = 0
    axes: list = field(default_factory=lambda: [0.] * 4)
    triggers: list = field(default_factory=lambda: [0.] * 2)
    intervals: set = field(default_factory=set)
    motion: bool = False
    peak_p99: float = 0.
    peak_gap: float = 0.

    @classmethod
    def begin(cls, row, now):
        if not row["connected"]:
            raise ValueError("Wake the controller first.")
        trial = cls(identity(row), now, row["timeouts"], row["vendor"], row["product"])
        trial.observe([row])
        return trial

    def observe(self, rows):
        row = next((r for r in rows if identity(r) == self.key), None)
        if row:
            self.timeouts = max(self.timeouts, row["timeouts"] - self.baseline)
        up = bool(row and row["connected"])
        self.losses += int(self.online and not up)
        self.returns += int(up and not self.online)
        self.online = up
        if not up:
            return
        self.seen |= int(row.get("physical_buttons", row["buttons"]))
        for i, v in enumerate((*row["left_stick"], *row["right_stick"])):
            self.axes[i] = max(self.axes[i], abs(v))
        for i, v in enumerate(row["triggers"]):
            self.triggers[i] = max(self.triggers[i], v)
        self.motion |= bool(row.get("motion") and row.get("motion_available") is not False)
        if row.get("interval_ms"):
            self.intervals.add(row["interval_ms"])
        if self.key[1] != "SDL3":
            self.peak_p99 = max(self.peak_p99, row["p99_ms"])
            self.peak_gap = max(self.peak_gap, row["max_gap_ms"])

    def report(self, now):
        # Allowlist only. No serial, address, paths, logs or assigned names.
        return dict(source=self.key[1], vid_pid=f"{self.vid:04x}:{self.pid:04x}",
                    seconds=int(now-self.started), online=self.online, disconnects=self.losses,
                    reconnects=self.returns, timeouts=self.timeouts, intervals_ms=sorted(self.intervals),
                    buttons=[b.name for b in Button if self.seen & b],
                    axis_peaks=[round(v, 2) for v in self.axes],
                    trigger_peaks=[round(v, 2) for v in self.triggers], motion_seen=self.motion,
                    rolling_gaps_ms=None if self.key[1] == "SDL3" else
                    dict(peak_p99=round(self.peak_p99, 2), maximum=round(self.peak_gap, 2)))


def summary(r):
    timing = r["rolling_gaps_ms"]
    return "\n".join([
        f"{r['source']}   {r['vid_pid']}   {r['seconds']} s   " + ("Online" if r['online'] else "Offline"),
        f"Disconnects {r['disconnects']}   Reconnects {r['reconnects']}   Timeouts {r['timeouts']}",
        "Negotiated intervals (ms)   " + (", ".join(map(str, r["intervals_ms"])) or "Unavailable"),
        (f"Rolling gaps   peak P99 {timing['peak_p99']} ms   maximum {timing['maximum']} ms"
         if timing else "SDL3 sampling cannot measure device report gaps."),
        "Buttons seen   " + ("  ".join(r["buttons"]) or "None yet"),
        f"Stick peaks LX LY RX RY   {r['axis_peaks']}   Triggers   {r['trigger_peaks']}",
        "Motion sample seen   " + ("Yes" if r["motion_seen"] else "No")
    ])
