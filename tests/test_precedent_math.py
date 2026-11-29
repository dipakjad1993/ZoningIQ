from __future__ import annotations

from app.engines.precedent import wilson


def test_wilson_interval_brackets_point_estimate():
    low, high, center = wilson(8, 12)
    assert 0 <= low <= center <= high <= 1


def test_wilson_zero_sample():
    assert wilson(0, 0) == (0.0, 0.0, 0.0)


def test_wilson_widens_for_small_samples():
    low_small, high_small, _ = wilson(1, 2)
    low_large, high_large, _ = wilson(50, 100)
    assert (high_small - low_small) > (high_large - low_large)
