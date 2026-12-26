"""Replay deterministic synthetic samples through the desktop and native codecs."""
from pathlib import Path
import random
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from joycon2link.input import sdl
from joycon2link.protocol.report import parse_input_report
from joycon2link.protocol.rumble import encode_band_packet, encode_rumble_packet
from joycon2link.protocol.usb_report import Model, SpecificReport

rng = random.Random(1320)
hands = {7: SpecificReport(Model.LEFT), 8: SpecificReport(Model.RIGHT)}
cases = []


def add(kind, raw):
    command = f"{kind} {raw.hex()}"
    specific = kind == "u" and raw[0] in hands
    payload = raw
    if specific:
        payload = hands[raw[0]].translate(raw)
    elif kind == "u":
        payload = raw[1:] if raw[0] == 5 else None
    if not payload or len(payload) < 8:
        cases.append((command, "invalid"))
        return
    s = parse_input_report(payload)
    values = [s.counter, int(s.buttons)]
    if s.left_stick and (not specific or raw[0] == 7):
        values.extend(s.left_stick)
    if s.right_stick and (not specific or raw[0] == 8):
        values.extend(s.right_stick)
    if s.mouse and not specific:
        m = s.mouse
        values.extend([m.x, m.y, m.squal, m.lod, int(m.lifted)])
    if s.battery_mv is not None:
        values.extend([s.battery_mv, s.charging_state])
    if not specific and s.temperature_raw is not None:
        values.append(s.temperature_raw)
    if not specific and s.imu_present:
        values.extend(s.accel)
        values.extend(s.gyro)
    cases.append((command, " ".join(map(str, values))))


# Exercise each wire bit alone, including reserved buttons, packed stick
# boundaries and every signed sensor bit. Keep the two grip counters live.
for size, prefix in ((63, None), (8, 7), (8, 8)):
    for bit in range(size * 8):
        raw = (1 << bit).to_bytes(size, "little")
        if prefix is None:
            add("c", raw)
            add("u", b"\x05" + raw)
        else:
            add("u", bytes([prefix]) + raw)

for n in range(1, 81):
    add("c", rng.randbytes(n))
    for prefix in (5, 7, 8, 9):
        add("u", bytes([prefix]) + rng.randbytes(n-1))
for q, lod in [(0,255), (1,255), (1,3071), (1,3072)]:
    add("c", bytes(20) + q.to_bytes(2,"little") + lod.to_bytes(2,"little"))
for i in range(512):
    add("c", rng.randbytes(64))
    for prefix in (7, 8):
        add("u", bytes([prefix]) + rng.randbytes(16))
    hi, lo = rng.randrange(-100,700), rng.randrange(-100,700)
    if i < 2:
        hi = lo = 0
    packet = encode_band_packet(i, hi, lo, pro=bool(i%2))
    cases.append((f"r {i} {hi} {lo} {i%2}", " ".join(map(str, packet))))

for pro in (0, 1):
    for amplitude in (-1024, -1, 0, 1, 452, 453, 454, 1023, 1024, 65535):
        packet = encode_rumble_packet(99, amplitude, pro=bool(pro))
        cases.append((f"r 99 {amplitude} {amplitude} {pro}", " ".join(map(str, packet))))

def add_mapped(mask, axes, deadzone):
    buttons = [bool(mask & (1 << i)) for i in range(len(sdl.KEYS))]
    bits, left, right, triggers = sdl.decode(buttons, axes, deadzone)
    # Desktop uses Xbox face names for SDL, Core uses Nintendo. Compare
    # physical positions, preserving every non-face bit from the decoder.
    bits = (bits & ~15) | ((bits & 5) << 1) | ((bits & 10) >> 1)
    sticks = [round(axis * 32768) for axis in (*left, *right)]
    travel = [round(value * 32767) for value in triggers]
    command = f"m {mask} {deadzone} " + " ".join(map(str, axes))
    cases.append((command, " ".join(map(str, [bits, *sticks, *travel]))))


for bit in range(len(sdl.KEYS)):
    add_mapped(1 << bit, [0] * 6, 0.)
for x, y, zone in [(181, 16383, .5), (0, 16384, .5), (581, 3889, .12), (1613, 6352, .2)]:
    add_mapped(0, [x, y, -y, -x, 11468, 11469], zone)
# Straddle the gate by one raw unit on each side, in both directions.
for radius in (1, 2048, 8192, 16384, 32766):
    for offset in (-1, 0, 1):
        value = radius + offset
        for sign in (-1, 1):
            add_mapped(0, [sign * value, 0, 0, -sign * value, -32768, 32767], radius / 32768)
for _ in range(1024):
    add_mapped(rng.randrange(1 << 18), [rng.randrange(-32768, 32768) for _ in range(6)],
               rng.choice([0., .06, .12, .2, .5]))

result = subprocess.run([sys.argv[1]], check=True, capture_output=True, text=True,
                        input="".join(command+"\n" for command, _ in cases), timeout=30)
for i, ((command, expected), actual) in enumerate(zip(cases, result.stdout.splitlines(), strict=True)):
    if actual.strip() != expected:
        raise SystemExit(f"Mismatch at {i} ({command}): expected {expected}, received {actual}")
print(f"{len(cases)} synthetic cases matched the desktop implementation.")
