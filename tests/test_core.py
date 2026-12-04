from fractions import Fraction

from benchtop.timecode import frames_to_tc, seconds_to_frames, tc_to_frames, to_fps
from benchtop.tools.silence import auto_threshold, cuts_from_silences, keep_ranges, merge


def test_fps_exact():
    assert to_fps(23.976) == Fraction(24000, 1001)
    assert to_fps("29.97") == Fraction(30000, 1001)
    assert to_fps("24000/1001") == Fraction(24000, 1001)
    assert to_fps(25) == 25


def test_timecode_round_trip():
    for fps in (24, 25, Fraction(24000, 1001), Fraction(30000, 1001), 60):
        for f in (0, 1, 23, 86400, 123457):
            assert tc_to_frames(frames_to_tc(f, fps), fps) == f
    assert frames_to_tc(86400, 24) == "01:00:00:00"
    assert seconds_to_frames(1.5, 24) == 36


def test_merge_and_keeps():
    assert merge([(0, 1), (0.5, 2), (3, 4)]) == [(0, 2), (3, 4)]
    cuts = cuts_from_silences([(0.0, 0.5), (3.0, 4.2), (7.9, 8.1)], 8.1, padding=0.1)
    # head and tail silence are cut flush; inner silence keeps 0.1 s of air each side
    assert cuts[0] == (0.0, 0.4)
    assert abs(cuts[1][0] - 3.1) < 1e-9 and abs(cuts[1][1] - 4.1) < 1e-9
    keeps = keep_ranges(8.1, cuts, min_keep=0.2)
    assert keeps[0][0] == 0.4 and abs(keeps[0][1] - 3.1) < 1e-9


def test_short_keeps_dropped():
    keeps = keep_ranges(10, [(1, 2), (2.1, 5)], min_keep=0.3)
    assert all(b - a >= 0.3 for a, b in keeps)
    assert (2, 2.1) not in keeps


def test_auto_threshold_sits_between_floor_and_speech():
    env = [0.001] * 50 + [0.4] * 50
    thr = auto_threshold(env)
    assert -60 < thr < -8
    assert thr > 20 * __import__("math").log10(0.001)
