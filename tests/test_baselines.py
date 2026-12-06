"""The baselines: theoretical echo of seasonal naive / mean / median, context parroting,
the forecaster interface and the NaN-aware variants (no GPU).

Run from the repo root:  python -m pytest -q
"""

import numpy as np
import pytest

from echo.baselines import context_parrot, seasonal_mean, seasonal_median, seasonal_naive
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


@pytest.mark.parametrize("seed", range(10))
def test_parrot_fullP_copies_a_full_period_without_tiling(seed):
    """fullP: the match is followed by at least one period, so a forecast of h = P
    is one contiguous slice of the context (never a short tail repeated).
    Burst of one period right before the origin: here the original tiles a short tail."""
    from echo.baselines import context_parrot_fullP
    start, _, _ = layout(C, P, 1, 0, P)
    ctx = inject(make_series(C, P, seed=seed), start, P, "burst", 5)
    out = context_parrot_fullP(ctx, P, P)
    assert any(np.array_equal(out, ctx[e:e + P]) for e in range(C - P + 1))


def test_context_parrot_match_may_end_at_L_minus_D():
    """Original algorithm: a window ending at L − D (just before the query) is allowed.
    Make it an exact copy of the query: the forecast is what follows it (the query
    itself, D points), tiled up to h."""
    D = 10
    ctx = np.random.default_rng(0).normal(size=C)
    ctx[C - 2 * D:C - D] = ctx[C - D:]
    np.testing.assert_array_equal(context_parrot(ctx, P, D=D), np.tile(ctx[C - D:], 3)[:P])


def test_context_parrot_match_may_not_end_at_L_minus_1():
    """A window ending at L − 1 overlaps the query: not allowed, even if it fits exactly.
    Constant last D + 1 points: the window ending at L − 1 equals the query; if it
    were chosen, the forecast would be the last value repeated."""
    D = 10
    ctx = np.random.default_rng(1).normal(size=C)
    ctx[C - D - 1:] = 7.0
    out = context_parrot(ctx, P, D=D)
    assert not np.all(out == 7.0)


def test_baselines_follow_the_forecaster_interface():
    from echo.baselines import batchify
    from echo.models import Forecaster
    f = batchify(seasonal_naive, P)
    assert isinstance(f, Forecaster)
    assert f(np.zeros((3, C)), P).shape == (3, P)


def test_fill_nan_seasonal_and_nan_aware_baselines():
    from echo.baselines import fill_nan_seasonal
    y = make_series(C, P, seed=0)
    x = y.copy()
    x[C - P + 3:C - P + 8] = np.nan
    f = fill_nan_seasonal(x, P)
    np.testing.assert_array_equal(f[C - P + 3:C - P + 8], y[C - 2 * P + 3:C - 2 * P + 8])
    assert not np.isnan(seasonal_mean(x, P, P)).any() and not np.isnan(seasonal_median(x, P, P)).any()
    np.testing.assert_array_equal(seasonal_mean(y, P, P), seasonal_mean(y.copy(), P, P))
