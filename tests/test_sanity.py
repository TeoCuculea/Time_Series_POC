"""Sanity checks on the metric and the data: no GPU, a few seconds.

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


def test_make_series_is_deterministic():
    np.testing.assert_array_equal(make_series(C, P, seed=3), make_series(C, P, seed=3))
    assert not np.array_equal(make_series(C, P, seed=3), make_series(C, P, seed=4))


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


def test_h3_reduction_is_nan_when_base_echo_is_small():
    import pandas as pd
    from echo.masking import H3_VARIANTS, h3_summary
    rows = []
    for base, model in ((0.6, "with_echo"), (0.1, "no_echo")):
        for i in range(10):
            for variant in H3_VARIANTS:     # untreated echo = base, every repair = 0
                rows.append(dict(model=model, period=24, amp=5, k=1, variant=variant,
                                 series=i, echo=base if variant == "untreated" else 0.0))
    out = h3_summary(pd.DataFrame(rows), n_boot=50)
    out = out[out.variant == "nan_mask"].set_index("model")
    assert out.loc["with_echo", "valid"] and out.loc["with_echo", "reduction"] == pytest.approx(1.0)
    assert not out.loc["no_echo", "valid"] and np.isnan(out.loc["no_echo", "reduction"])


def test_make_twins_uses_the_given_clean_series():
    from echo.data import make_twins
    rng = np.random.default_rng(0)
    clean = rng.normal(size=(3, C))          # any series, not from make_series
    start, lo, hi = layout(C, P, 1, OFF, L)
    tw = make_twins(clean, start, L, "level", [1.0, 2.0, -1.0], lo, hi)
    assert tw.anom.shape == clean.shape and (tw.start, tw.lo, tw.hi) == (start, lo, hi)
    np.testing.assert_array_equal(tw.clean, clean)
    outside = np.ones(C, dtype=bool)
    outside[start:start + L] = False
    np.testing.assert_array_equal(tw.anom[:, outside], clean[:, outside])
    np.testing.assert_allclose(tw.inj, np.array([1.0, 2.0, -1.0]) * clean.std(axis=1))


@pytest.mark.parametrize("n_ctx", [4, 8])
def test_context_length_reaches_the_experiments(n_ctx):
    """seasonal mean over n_ctx periods -> echo = 1 / n_ctx, if n_periods_ctx is passed through."""
    from echo.baselines import batchify
    from echo.persistence import persistence_test
    rows, _ = persistence_test({"mean": batchify(seasonal_mean, P)}, periods=(P,), n_series=5,
                               n_periods_ctx=n_ctx)
    assert np.mean([r["echo_phase"] for r in rows]) == pytest.approx(1 / n_ctx)


def test_mad_scale_matches_noise_and_ignores_anomalies():
    """Seasonal differences of Gaussian noise σ have std σ·√2; MAD recovers it.
    A 10σ level over P/2 (it touches ~14% of the seasonal differences) moves the
    MAD by < 35%, while the std more than doubles."""
    from echo.data import series_scale
    y = make_series(C, P, noise=0.1, seed=0)
    assert series_scale(y, "mad", P) == pytest.approx(0.1 * np.sqrt(2), rel=0.15)
    start, _, _ = layout(C, P, 1, OFF, L)
    y_anom = inject(y, start, L, "level", 10)
    assert series_scale(y_anom, "mad", P) < 1.35 * series_scale(y, "mad", P)
    assert series_scale(y_anom, "std") > 2 * series_scale(y, "std")
    with pytest.raises(ValueError):
        series_scale(y, "mad")


def test_inject_default_scale_is_std():
    y = make_series(C, P, seed=1)
    np.testing.assert_array_equal(inject(y, 10, 5, "level", 2),
                                  inject(y, 10, 5, "level", 2, sd_method="std"))
    assert (inject(y, 10, 5, "level", 2) - y)[10] == pytest.approx(2 * y.std())


def test_repair_seasonal_med3_ignores_one_bad_period():
    """A spike one period before the segment: 'seasonal' copies it, the median of 3 does not."""
    from echo.data import repair
    y = make_series(C, P, noise=0.0, seed=2)        # exactly periodic
    start = C - P + OFF
    bad = y.copy()
    bad[start - P + 3] += 10                         # same phase, one period earlier
    fixed = repair(bad, start, L, "seasonal_med3", P)
    np.testing.assert_allclose(fixed[start:start + L], y[start:start + L])
    assert repair(bad, start, L, "seasonal", P)[start + 3] == pytest.approx(y[start + 3] + 10)
    np.testing.assert_array_equal(fixed[:start], bad[:start])   # nothing else touched


def test_proportional_configs():
    from echo.data import AnomalyConfig, proportional_configs
    assert proportional_configs(24, [("burst", 0.25), ("burst", 0.5), ("level", 1.0)]) == [
        AnomalyConfig("burst", 6, 5), AnomalyConfig("burst", 12, 5), AnomalyConfig("level", 24, 0)]
    assert proportional_configs(48, [("burst", 0.5)])[0].offset == 10


def test_layout_example():
    assert layout(192, 24, 1, 5, 12) == (173, 5, 17)


def test_baselines_follow_the_forecaster_interface():
    from echo.baselines import batchify
    from echo.models import Forecaster
    f = batchify(seasonal_naive, P)
    assert isinstance(f, Forecaster)
    assert f(np.zeros((3, C)), P).shape == (3, P)


def test_cli_options_keep_their_old_meaning():
    from echo.cli import parse_args
    a = parse_args([])
    assert a.chronos is None and a.tsfm is None and a.n == 100 and a.period == 24 and a.len is None
    assert a.suffix == ""        # default: the usual output file names
    a = parse_args(["--chronos", "--grid2", "--n", "7"])        # --chronos alone = all models
    assert a.chronos == "" and a.grid2 and a.n == 7
    a = parse_args(["--tsfm", "small,c2", "--plot", "--amp", "3", "--len", "0.5"])
    assert a.tsfm == "small,c2" and a.plot and a.amp == 3.0 and a.len == 0.5
    with pytest.raises(SystemExit):
        parse_args(["--mai"])        # no abbreviations: --mai is not --main


def test_migration_renames_labels_and_keeps_numbers_as_text():
    """scripts/migrate_names_en.py: header + listed string columns only; idempotent."""
    import importlib.util
    import pathlib
    path = pathlib.Path(__file__).parents[1] / "scripts" / "migrate_names_en.py"
    spec = importlib.util.spec_from_file_location("migrate_names_en", path)
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    old = ("model,variant,reducere,echo\r\n"
           "m,anomalie,,0.1000000000000000055\r\n"
           "m,masca,0.97,-1e-17\r\n")
    new, n = mig.migrate_text(old)
    assert new == ("model,variant,reduction,echo\r\n"
                   "m,untreated,,0.1000000000000000055\r\n"
                   "m,nan_mask,0.97,-1e-17\r\n")
    assert n == 3 and mig.migrate_text(new) == (new, 0)
