"""Decode the common Joy-Con 2 BLE input notification.

The notification is USB input report 0x05 with the report id removed.
Default field offsets follow ndeadly hid_reports.md, which agree with the
joycon2android measurements for buttons (once the documented uint32 base is
taken into account), sticks at 0x0A, and the IMU at 0x30.

joycon2cpp's README places the sticks at 0x08. That layout is selectable with
stick_offset but is not the default. IMU offsets agree across those sources.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntFlag
from functools import lru_cache

from joycon2link.protocol.mouse import MouseSample, parse_mouse


from joycon2link.protocol.native import bundled_decoder

_NATIVE_DECODE = bundled_decoder()


class Button(IntFlag):
    """Bits of the little-endian button word at offset 0x04.

    joycon2android lists the same bits as a uint32 at offset 0x03, which shifts
    every mask by 8. Y = 0x00000100 in that write-up is byte 0x04 bit 0 here.
    """

    Y = 0x00000001
    X = 0x00000002
    B = 0x00000004
    A = 0x00000008
    SR_R = 0x00000010
    SL_R = 0x00000020
    R = 0x00000040
    ZR = 0x00000080
    MINUS = 0x00000100
    PLUS = 0x00000200
    STICK_R = 0x00000400
    STICK_L = 0x00000800
    HOME = 0x00001000
    CAPTURE = 0x00002000
    CHAT = 0x00004000
    DOWN = 0x00010000
    UP = 0x00020000
    RIGHT = 0x00040000
    LEFT = 0x00080000
    SR_L = 0x00100000
    SL_L = 0x00200000
    L = 0x00400000
    ZL = 0x00800000
    GR = 0x01000000
    GL = 0x02000000

    @classmethod
    def _missing_(cls, value):
        # IntFlag normally interns every combination forever. Keep arbitrary
        # report masks out of that permanent table on long-running readers.
        if isinstance(value, int) and -0x04000000 <= value <= 0x03FFFFFF:
            return _button_combination(value & 0x03FFFFFF)
        return super()._missing_(value)


_SINGLE_BUTTONS = {int(flag): flag for flag in Button}
_KNOWN_BUTTONS = sum(_SINGLE_BUTTONS)


@lru_cache(maxsize=2048)
def _button_combination(value: int) -> Button:
    if value in _SINGLE_BUTTONS:
        return _SINGLE_BUTTONS[value]
    member = int.__new__(Button, value)
    member._value_ = value
    names = [flag.name for bit, flag in _SINGLE_BUTTONS.items() if value & bit and flag.name]
    unknown = value & ~_KNOWN_BUTTONS
    if names and unknown:
        names.append(str(unknown))
    object.__setattr__(member, "_name_", "|".join(names) if names else None)
    return member


@dataclass(frozen=True)
class InputReport:
    counter: int
    buttons: Button
    left_stick: tuple[int, int] | None
    right_stick: tuple[int, int] | None
    accel: tuple[int, int, int] | None
    gyro: tuple[int, int, int] | None
    battery_mv: int | None
    charging_state: int | None
    temperature_raw: int | None
    mouse: MouseSample | None = None

    @property
    def imu_present(self) -> bool:
        return self.accel is not None and self.gyro is not None


def unpack_stick(raw: bytes) -> tuple[int, int]:
    """12-bit X then 12-bit Y, little-endian, as measured by joycon2android."""

    if len(raw) < 3:
        raise ValueError("stick field is 3 bytes")
    value = raw[0] | (raw[1] << 8) | (raw[2] << 16)
    return value & 0xFFF, (value >> 12) & 0xFFF


def _i16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 2], "little", signed=True)


def _u16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 2], "little", signed=False)


def parse_input_report(
    data: bytes,
    *,
    stick_offset: int = 0x0A,
    imu_offset: int = 0x30,
) -> InputReport:
    if len(data) < 8:
        raise ValueError(f"input report too short ({len(data)} bytes)")
    if (_NATIVE_DECODE is not None and stick_offset == 10 and imu_offset == 48
            and isinstance(data, bytes)):
        v = _NATIVE_DECODE(data)
        if v is not None:
            flags = v[0]
            return InputReport(
                counter=v[1], buttons=Button(v[2]),
                left_stick=(v[3], v[4]) if flags & 1 else None,
                right_stick=(v[5], v[6]) if flags & 1 else None,
                mouse=MouseSample(v[7], v[8], v[9], v[10]) if flags & 2 else None,
                battery_mv=v[11] if flags & 4 else None,
                charging_state=v[12] if flags & 4 else None,
                temperature_raw=v[13] if flags & 8 else None,
                accel=(v[14], v[15], v[16]) if flags & 16 else None,
                gyro=(v[17], v[18], v[19]) if flags & 16 else None,
            )
    counter = int.from_bytes(data[0:4], "little")
    buttons = Button(int.from_bytes(data[4:8], "little") & 0x03FFFFFF)

    left = right = None
    if len(data) >= stick_offset + 6:
        left = unpack_stick(data[stick_offset : stick_offset + 3])
        right = unpack_stick(data[stick_offset + 3 : stick_offset + 6])

    battery = charging = temperature = None
    # These sit at fixed offsets in the common report, ahead of the IMU.
    if len(data) >= 0x22:
        battery = _u16(data, 0x1F)
        charging = data[0x21]
    if len(data) >= 0x30:
        temperature = _i16(data, 0x2E)

    accel = gyro = None
    if len(data) >= imu_offset + 12:
        accel = (
            _i16(data, imu_offset),
            _i16(data, imu_offset + 2),
            _i16(data, imu_offset + 4),
        )
        gyro = (
            _i16(data, imu_offset + 6),
            _i16(data, imu_offset + 8),
            _i16(data, imu_offset + 10),
        )

    return InputReport(
        counter=counter,
        buttons=buttons,
        left_stick=left,
        right_stick=right,
        accel=accel,
        gyro=gyro,
        battery_mv=battery,
        charging_state=charging,
        temperature_raw=temperature,
        mouse=parse_mouse(data),
    )
