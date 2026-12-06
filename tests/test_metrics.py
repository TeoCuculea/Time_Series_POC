"""Data, metrics and summaries: series, twins, σ scales, layouts, bootstrap / cluster CIs and
the order independence of the summaries (no GPU, a few seconds).

Run from the repo root:  python -m pytest -q
"""

import numpy as np
import pytest

from echo.baselines import seasonal_mean
from echo.data import inject, layout, make_series


P, N_PER, L, OFF = 24, 8, 12, 5      # burst P/2 at offset 5, context of 8 periods
C = N_PER * P


def _shuffle_and_add_group(df, col, value):
    """Rows in random order + one extra group (copy, renamed) that is visited first."""
    extra = df[df[col] == df[col].iloc[0]].assign(**{col: value})
    import pandas as pd
    return pd.concat([extra, df]).sample(frac=1, random_state=1).reset_index(drop=True)


def test_make_series_is_deterministic():
    np.testing.assert_array_equal(make_series(C, P, seed=3), make_series(C, P, seed=3))
    assert not np.array_equal(make_series(C, P, seed=3), make_series(C, P, seed=4))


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


def test_proportional_configs():
    from echo.data import AnomalyConfig, proportional_configs
    assert proportional_configs(24, [("burst", 0.25), ("burst", 0.5), ("level", 1.0)]) == [
        AnomalyConfig("burst", 6, 5), AnomalyConfig("burst", 12, 5), AnomalyConfig("level", 24, 0)]
    assert proportional_configs(48, [("burst", 0.5)])[0].offset == 10


def test_layout_example():
    assert layout(192, 24, 1, 5, 12) == (173, 5, 17)


def test_group_seed_normalizes_numbers():
    from echo.metrics import group_seed
    assert group_seed("m", np.int64(24), 5.0, "echo") == group_seed("m", 24, 5, "echo")
    assert group_seed("m", 24, 5, "echo") != group_seed("m", 48, 5, "echo")


def test_bootstrap_ci_does_not_depend_on_row_or_group_order():
    """Same group -> same mean and interval, whatever the order of rows and groups."""
    import pandas as pd
    from echo.masking import H3_VARIANTS, h3_summary
    from echo.metrics import mean_ci_table
    rng = np.random.default_rng(0)
    df = pd.DataFrame([dict(model=m, period=P_, amp=5, k=1, series=i, echo=rng.normal(0.3, 0.2),
                            ratio=np.exp(rng.normal()))
                       for m in ("m1", "m2") for P_ in (24, 48) for i in range(30)])
    keys = ["model", "period", "amp", "k"]
    for metric, geo in (("echo", False), ("ratio", True)):
        a = mean_ci_table(df, keys, metric, geometric=geo)
        b = mean_ci_table(_shuffle_and_add_group(df, "model", "a0"), keys, metric, geometric=geo)
        pd.testing.assert_frame_equal(a, b[b.model != "a0"].reset_index(drop=True))
    h3 = pd.DataFrame([dict(model=m, period=24, amp=5, k=1, variant=v, series=i,
                            echo=rng.normal(0.4 if v == "untreated" else 0.05, 0.1))
                       for m in ("m1", "m2") for v in H3_VARIANTS for i in range(30)])
    a = h3_summary(h3, n_boot=200)
    b = h3_summary(_shuffle_and_add_group(h3, "model", "a0"), n_boot=200)
    pd.testing.assert_frame_equal(a, b[b.model != "a0"].reset_index(drop=True))


def test_plausibility_summary_does_not_depend_on_row_or_label_order():
    import pandas as pd
    from echo.plausibility import plausibility_summary
    rng = np.random.default_rng(0)
    variants = [("sweep", m) for m in (0.5, 0.75, 0.95, 1.25)] + [
        (v, np.nan) for v in ("in_range", "out_range", "drop_in", "drop_out")]
    df = pd.DataFrame([dict(model="m1", period=24, pos=j, level=0.5, label=lab, variant=v, mult=mu,
                            series=i, a_in=1.0, d_in=1.0, echo=rng.normal(0.3, 0.1),
                            shift_sigma=rng.normal())
                       for j, lab in enumerate(("trough", "slope")) for v, mu in variants
                       for i in range(20)])
    a, _ = plausibility_summary(df, n_boot=200)
    b, _ = plausibility_summary(_shuffle_and_add_group(df, "label", "a0"), n_boot=200)
    pd.testing.assert_frame_equal(a, b[b.label != "a0"].reset_index(drop=True))


def test_position_r2_does_not_depend_on_label_names():
    """Rows beyond the last amplitude bin are dropped, so the reference label does not matter."""
    import pandas as pd
    from echo.plausibility import position_r2
    rng = np.random.default_rng(0)
    df = pd.DataFrame(dict(model="m1", period=24, amp=rng.uniform(0.2, 15, 600),
                           label=rng.choice(["trough", "slope", "peak"], 600),
                           echo=rng.normal(0.3, 0.1, 600)))
    a = position_r2(df)
    b = position_r2(df.assign(label=df["label"].map({"trough": "z", "slope": "y", "peak": "x"})))
    np.testing.assert_allclose(a["r2_amp_pos"], b["r2_amp_pos"], atol=1e-12)


def test_seed_spread_definitions():
    # 2 configurations x 2 series x 3 seeds: half-range of the mean, mean SD of a series
    import pandas as pd
    from echo.grid import seed_spread
    rows = [dict(seed=s, period=24, len_frac=lf, series=i, echo=e)
            for lf, vals in ((0.5, {0: (0.0, 0.2), 1: (0.1, 0.2), 2: (0.2, 0.2)}),
                             (1.0, {0: (1.0, 1.0), 1: (1.0, 1.0), 2: (1.0, 1.0)}))
            for s, pair in vals.items() for i, e in enumerate(pair)]
    spread, tab = seed_spread(pd.DataFrame(rows))
    # P/2: means 0.1, 0.15, 0.2 -> half-range 0.05; SDs 0.1 and 0 (P/2), 0 and 0 (P) -> mean 0.025
    assert np.isclose(spread["mean_halfrange"], 0.05)
    assert np.isclose(spread["series_sd"], 0.025)
    assert len(tab) == 2


def test_cluster_ci_equals_plain_ci_with_one_row_per_cluster():
    import pandas as pd
    from echo.metrics import bootstrap_ci, cluster_bootstrap_ci, mean_ci_table
    x = np.random.default_rng(1).normal(size=40)
    assert np.allclose(cluster_bootstrap_ci(x, np.arange(40), seed=7), bootstrap_ci(x, seed=7))
    df = pd.DataFrame(dict(model="m", series=np.arange(40), echo=x, week=[f"W{i:02d}" for i in range(40)]))
    a = mean_ci_table(df, ["model"], "echo")
    b = mean_ci_table(df, ["model"], "echo", cluster="week")
    assert np.allclose(a[["mean", "ci_lo", "ci_hi"]].values, b[["mean", "ci_lo", "ci_hi"]].values)
    assert b["n_clusters"].iloc[0] == 40
    # clusters of 2 identical rows: same mean, wider CI than treating the rows as independent
    df2 = pd.DataFrame(dict(model="m", series=np.arange(80), echo=np.repeat(x, 2),
                            week=np.repeat([f"W{i:02d}" for i in range(40)], 2)))
    c, d = mean_ci_table(df2, ["model"], "echo", cluster="week"), mean_ci_table(df2, ["model"], "echo")
    assert np.isclose(c["mean"].iloc[0], x.mean()) and c["n_clusters"].iloc[0] == 40
    assert (c.ci_hi - c.ci_lo).iloc[0] > (d.ci_hi - d.ci_lo).iloc[0]
