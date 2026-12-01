"""Sanity checks on the metric and the data: no GPU, a few seconds.

Run from the repo root:  python -m pytest -q
"""

import numpy as np
import pytest

from echo.baselines import seasonal_mean, seasonal_median, seasonal_naive
from echo.data import inject, layout, make_series
from echo.metrics import echo_ratio

P, N_PER, L, OFF = 24, 8, 12, 5      # burst P/2 at offset 5, context of 8 periods
C = N_PER * P


def mean_echo(baseline, k, n_series=20, amp=5):
    """Mean echo of a baseline over n_series twins (burst of length L, offset OFF)."""
    start, lo, hi = layout(C, P, k, OFF, L)
    echoes = []
    for s in range(n_series):
        clean = make_series(C, P, seed=s)
        anom = inject(clean, start, L, "burst", amp)
        inj = (anom[start:start + L] - clean[start:start + L]).mean()
        echoes.append(echo_ratio(baseline(anom, P, P), baseline(clean, P, P), lo, hi, inj)[0])
    return np.mean(echoes)


def test_seasonal_naive_echo_is_1_at_k1():
    assert mean_echo(seasonal_naive, k=1) == pytest.approx(1.0)


def test_seasonal_naive_echo_is_0_at_k2():
    assert mean_echo(seasonal_naive, k=2) == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize("k", [1, 2])
def test_seasonal_mean_echo_is_one_over_n_periods(k):
    assert mean_echo(seasonal_mean, k=k) == pytest.approx(1 / N_PER)


@pytest.mark.parametrize("k", [1, 2])
def test_seasonal_median_echo_is_about_0(k):
    assert abs(mean_echo(seasonal_median, k=k)) < 0.05


def test_make_series_is_deterministic():
    np.testing.assert_array_equal(make_series(C, P, seed=3), make_series(C, P, seed=3))
    assert not np.array_equal(make_series(C, P, seed=3), make_series(C, P, seed=4))


def test_layout_example():
    assert layout(192, 24, 1, 5, 12) == (173, 5, 17)
