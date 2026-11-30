"""
Tests for green windows, calibration and signal helpers
(pure Python: no SUMO needed).
"""

import config
from ml.calibrate import build_calibrator, group_of, percentile
from signals.green_corridor import yellow_towards, edge_of_lane
from signals.windows import plan_window


def test_fixed_window_uses_middle_guess():
    start, end = plan_window("fixed", 100, 40, 30, 70)
    assert start == 100 + 40 - config.LEAD_SECONDS
    assert end == 100 + 40 + config.CLEAR_SECONDS


def test_our_window_uses_range():
    start, end = plan_window("ours", 100, 40, 30, 55)
    assert start == 100 + 30 - config.LEAD_SECONDS
    assert end == 155


def test_window_never_longer_than_max_green():
    start, end = plan_window("ours", 0, 200, 50, 400)
    assert end == 400
    assert end - start == config.MAX_GREEN_SECONDS


def test_percentile():
    numbers = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert percentile(numbers, 0.0) == 0
    assert percentile(numbers, 0.5) == 5
    assert percentile(numbers, 1.0) == 10


def test_calibrator_shifts_a_too_fast_guess():
    # Every real time is 20 s slower than the middle guess, width 10 s.
    pairs = []
    for index in range(100):
        guess = {"mid": 100.0, "add_low": 95.0, "add_high": 105.0}
        pairs.append((guess, 120.0))
    calibrator = build_calibrator(pairs)
    low, high = calibrator.calibrated_range({"mid": 100.0, "add_low": 95.0, "add_high": 105.0}, 0.9)
    assert low == 120 and high == 120


def test_calibrated_range_covers_the_right_share():
    # Real times spread evenly from -50 s to +49 s around the guess.
    pairs = []
    for miss in range(-50, 50):
        pairs.append(({"mid": 100.0, "add_low": 90.0, "add_high": 110.0}, 100.0 + miss))
    calibrator = build_calibrator(pairs)
    low, high = calibrator.calibrated_range({"mid": 100.0, "add_low": 90.0, "add_high": 110.0}, 0.8)
    inside = 0
    for guess, real in pairs:
        if low <= real <= high:
            inside = inside + 1
    assert 78 <= inside <= 84


def test_groups():
    assert group_of(10) == 0
    assert group_of(60) == 1
    assert group_of(1000) == 4


def test_yellow_only_where_green_turns_red():
    assert yellow_towards("GGrr", "rrGG") == "yyrr"
    assert yellow_towards("GGrr", "GGrr") == "GGrr"


def test_edge_of_lane():
    assert edge_of_lane("e_12_34_1") == "e_12_34"


def test_clock_time():
    from signals.green_corridor import clock
    assert clock(0) == "8:00:00"
    assert clock(1830) == "8:30:30"
