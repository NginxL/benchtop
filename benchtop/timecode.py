"""Frame rates, timecode and time conversions.

Frame rates are kept as Fractions so 23.976 is exactly 24000/1001 and nothing drifts.
Timecode is non-drop-frame. Drop-frame is an open issue (see docs/good-first-issues.md).
"""
from __future__ import annotations

from fractions import Fraction

_NTSC = {
    23.976: Fraction(24000, 1001),
    29.97: Fraction(30000, 1001),
    47.952: Fraction(48000, 1001),
    59.94: Fraction(60000, 1001),
    119.88: Fraction(120000, 1001),
}


def to_fps(value) -> Fraction:
    """Accept 24, 23.976, '23.976', '24000/1001', Fraction. Return an exact Fraction."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, str):
        value = value.strip()
        if "/" in value:
            num, den = value.split("/", 1)
            return Fraction(int(num), int(den))
        value = float(value)
    if isinstance(value, int):
        return Fraction(value)
    for approx, exact in _NTSC.items():
        if abs(float(value) - approx) < 0.005:
            return exact
    return Fraction(value).limit_denominator(1001)


def nominal(fps: Fraction) -> int:
    """Timecode base: 24 for 23.976, 30 for 29.97."""
    return int(round(float(fps)))


def frames_to_tc(frames: int, fps) -> str:
    fps = to_fps(fps)
    base = nominal(fps)
    sign = "-" if frames < 0 else ""
    frames = abs(int(frames))
    ff = frames % base
    total_s = frames // base
    return f"{sign}{total_s // 3600:02d}:{(total_s // 60) % 60:02d}:{total_s % 60:02d}:{ff:02d}"


def tc_to_frames(tc: str, fps) -> int:
    fps = to_fps(fps)
    base = nominal(fps)
    parts = tc.replace(";", ":").split(":")
    if len(parts) != 4:
        raise ValueError(f"Not a timecode: {tc!r}")
    hh, mm, ss, ff = (int(p) for p in parts)
    return ((hh * 60 + mm) * 60 + ss) * base + ff


def frames_to_seconds(frames: int, fps) -> float:
    return float(Fraction(int(frames)) / to_fps(fps))


def seconds_to_frames(seconds: float, fps, rounding: str = "nearest") -> int:
    exact = Fraction(seconds).limit_denominator(1_000_000) * to_fps(fps)
    if rounding == "floor":
        return int(exact.__floor__())
    if rounding == "ceil":
        return int(exact.__ceil__())
    return int(round(exact))


def fps_label(fps) -> str:
    f = float(to_fps(fps))
    return f"{f:.3f}".rstrip("0").rstrip(".")
