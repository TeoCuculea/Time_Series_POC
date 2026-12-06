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
    a = parse_args(["--explain", "--tsfm", "moirai", "--suffix", "_moirai"])
    assert a.explain and a.seed is None and a.suffix == "_moirai"


def test_typical_seed_and_explain_forecasts(tmp_path):
    """typical_seed: the series closest to the mean; explain npz files merge on load."""
    import pandas as pd
    from echo.baselines import batchify
    from echo.plots import explain_forecasts, load_explain, typical_seed
    csv = tmp_path / "g.csv"
    pd.DataFrame(dict(model="m", period=24, kind="burst", len_frac=0.5, amp=5, k=1,
                      series=range(4), echo=[0.0, 0.25, 0.5, 0.9])).to_csv(csv, index=False)
    assert typical_seed(csv, model="m") == 2            # mean 0.4125 -> series 2 (0.5)
    naive = batchify(seasonal_naive, P)
    q3 = lambda b, h: np.repeat(naive(b, h)[..., None], 3, axis=-1)     # (n, h, 3)
    explain_forecasts({"a": q3}, seeds=[7, 21], out=str(tmp_path / "e1.npz"))
    explain_forecasts({"b": q3}, seeds=[7], out=str(tmp_path / "e2.npz"))
    data = load_explain([tmp_path / "e1.npz", tmp_path / "e2.npz"])
    assert data["s7__a__clean"].shape == (P, 3) and "s21__a__off5" in data and "s7__b__off5" in data
    # seasonal naive copies the last period: echo 1 at offset P/5
    from echo.plots import explain_setup
    _, twins, _ = explain_setup(7)
    tw = twins[5]
    d = (data["s7__a__off5"][:, 1] - data["s7__a__clean"][:, 1]) / tw.inj[0]
    assert d[tw.lo:tw.hi].mean() == pytest.approx(1.0)


def _shuffle_and_add_group(df, col, value):
    """Rows in random order + one extra group (copy, renamed) that is visited first."""
    extra = df[df[col] == df[col].iloc[0]].assign(**{col: value})
    import pandas as pd
    return pd.concat([extra, df]).sample(frac=1, random_state=1).reset_index(drop=True)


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


def test_repeated_twins_keep_sigma_and_match_make_twins_at_m1():
    from echo.data import make_twins, make_twins_repeated
    clean = np.array([make_series(C, P, seed=s) for s in range(3)])
    starts = [layout(C, P, j, OFF, L)[0] for j in (1, 2, 3, 4)]
    _, lo, hi = layout(C, P, 1, OFF, L)
    one = make_twins(clean, starts[0], L, "burst", 5, lo, hi)
    rep1 = make_twins_repeated(clean, starts[:1], L, "burst", 5, lo, hi)
    np.testing.assert_array_equal(one.anom, rep1.anom)
    rep4 = make_twins_repeated(clean, starts, L, "burst", 5, lo, hi)
    dev = rep4.anom - clean
    for s in starts[1:]:                      # every occurrence has the same absolute shape
        np.testing.assert_allclose(dev[:, s:s + L], dev[:, starts[0]:starts[0] + L])
    np.testing.assert_allclose(rep4.inj, one.inj)


def test_fill_nan_seasonal_and_nan_aware_baselines():
    from echo.baselines import fill_nan_seasonal
    y = make_series(C, P, seed=0)
    x = y.copy()
    x[C - P + 3:C - P + 8] = np.nan
    f = fill_nan_seasonal(x, P)
    np.testing.assert_array_equal(f[C - P + 3:C - P + 8], y[C - 2 * P + 3:C - 2 * P + 8])
    assert not np.isnan(seasonal_mean(x, P, P)).any() and not np.isnan(seasonal_median(x, P, P)).any()
    np.testing.assert_array_equal(seasonal_mean(y, P, P), seasonal_mean(y.copy(), P, P))


def test_h4_baselines_follow_the_theory():
    """naive: 1,1,1,1 untreated; 0,1,1,1 nan_mask; mean: m/8 untreated (10 series, P=24)."""
    import pandas as pd
    from echo.recurrence import h4_test
    df = pd.DataFrame(h4_test({}, periods=(24,), n_series=10, remedies=("untreated", "nan_mask")))
    e = df.groupby(["model", "remedy", "m"]).echo.mean()
    for m in (1, 2, 4, 8):
        assert e["seasonal_naive", "untreated", m] == pytest.approx(1.0)
        assert e["seasonal_naive", "nan_mask", m] == pytest.approx(0.0 if m == 1 else 1.0, abs=0.02)
        assert e["seasonal_mean", "untreated", m] == pytest.approx(m / 8)


def test_h4_summary_f_k_and_verdict():
    import pandas as pd
    from echo.recurrence import h4_summary, h4_verdict
    rng = np.random.default_rng(0)
    rows = []
    # model "keeps": the remedy removes m=1 and keeps m=8; "breaks": removes both
    for model, e8_rem in (("keeps", 0.9), ("breaks", 0.1)):
        for how in ("untreated", "nan_mask"):
            for m in (1, 2, 4, 8):
                mu = {1: 0.4 if how == "untreated" else 0.0, 8: 0.9 if how == "untreated" else e8_rem}.get(m, 0.5)
                rows += [dict(model=model, period=24, remedy=how, m=m, series=i,
                              echo=mu + 0.02 * rng.standard_normal()) for i in range(30)]
    s = h4_summary(pd.DataFrame(rows), n_boot=300).set_index(["model", "remedy"])
    assert s.loc[("keeps", "nan_mask"), "F"] and s.loc[("keeps", "nan_mask"), "K"]
    assert s.loc[("breaks", "nan_mask"), "F"] and s.loc[("breaks", "nan_mask"), "K"] == False   # noqa: E712
    assert h4_verdict(s.reset_index(), "nan_mask")[0].startswith("destroys")   # 1 of 2 fails

def test_concat_grid2_order_and_idempotent():
    # 2 configurations x (1 baseline + 1 .venv model), plus T5 and Moirai from separate files
    import pandas as pd
    from echo.grid import concat_grid2

    def rows(models, cfgs=((24, 0.5), (48, 1.0))):
        return pd.DataFrame([dict(model=m, period=P, kind="burst", L=int(P * f), len_frac=f, offset=0,
                                  amp=5, k=1, series=s, echo=float(len(m) + s))
                             for P, f in cfgs for m in models for s in range(2)])
    venv = rows(["seasonal_naive", "tirex"])
    extra = {"chronos_t5_small": rows(["seasonal_naive", "chronos_t5_small"]),
             "moirai_2_small": rows(["seasonal_naive", "moirai_2_small"])}
    out = concat_grid2(venv, extra)
    assert len(out) == 16
    # inside each configuration: .venv models first, then T5, then Moirai
    assert list(out["model"].iloc[:8:2]) == ["seasonal_naive", "tirex", "chronos_t5_small", "moirai_2_small"]
    assert list(out["period"].iloc[[0, 7, 8]]) == [24, 24, 48]
    assert concat_grid2(out, extra).equals(out)          # running it again changes nothing
    assert concat_grid2(out.iloc[::-1].reset_index(drop=True), extra)["model"].value_counts().eq(4).all()


def test_h3_reference_seasonal_naive():
    # seasonal_naive at k = 1: untreated copies the anomaly (1), seasonal removes it (≈ 0),
    # NaN repairs give no echo (the baseline takes no NaN)
    import pandas as pd
    from echo.masking import h3_reference
    df = pd.DataFrame(h3_reference(periods=(24,), amps=(5,), n_series=5))
    m = df.groupby("variant")["echo"].mean()
    assert np.isclose(m["untreated"], 1.0)
    assert abs(m["seasonal"]) < 0.05           # noise only (5 series)
    assert df[df["variant"].str.startswith("nan_mask")]["echo"].isna().all()
    assert df["width_abs_in"].isna().all()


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


def test_t5_samples_test_with_a_fake_sampler(tmp_path):
    # a sampler that copies the last period (seasonal naive) in every path: echo 1 on the
    # medians and on the means, no spread across paths; the figure data round-trips
    from echo.explore_t5 import load_show, save_show, t5_samples_test

    def samples(batch, h):
        last = np.asarray(batch)[:, -h:]
        return np.repeat(last[:, None, :], 4, axis=1)
    rows, show = t5_samples_test(samples, periods=(24,), n_series=3, n_show=2)
    assert len(rows) == 4 * 3
    for r in rows:
        assert np.isclose(r["echo_median"], 1) and np.isclose(r["echo_mean"], 1) and r["sample_sd"] == 0
    save_show(show, tmp_path / "s.npz")
    back = load_show(tmp_path / "s.npz")
    assert list(back) == ["P24_gap0", "P24_gap12"] and back["P24_gap12"]["anom"].shape == (2, 4, 24)


# ---------------------------------------------------------------- real-data pilot (docs/REAL_design.md)

def _fake_real_data(seed=0):
    """Hourly 2026 series in Europe/Berlin time, the same daily shape in all 5 regions (no file)."""
    import pandas as pd
    from echo.real import REGIONS, TZ
    idx = pd.date_range("2026-01-01", "2026-12-03 23:00", freq="h", tz=TZ)
    rng = np.random.default_rng(seed)
    y = 1000 + 100 * np.sin(2 * np.pi * idx.hour.values / 24) + rng.normal(0, 5, len(idx))
    return {r: pd.Series(y.copy(), index=idx, name=r) for r in REGIONS}


@pytest.fixture(scope="module")
def fake_real():
    from echo.real import candidate_windows
    data = _fake_real_data()
    s = data["TenneT"]
    s.iloc[s.index.get_loc(s.index[(s.index.month == 7) & (s.index.day == 7)][12])] += 5000   # extreme hour
    s.iloc[s.index.get_loc(s.index[(s.index.month == 9) & (s.index.day == 8)][3])] = np.nan   # missing hour
    return data, candidate_windows(data)


def test_real_window_filters(fake_real):
    # holidays (national, and regional only where the Land belongs to the zone), DST,
    # extreme and missing hours drop the windows that contain them
    data, c = fake_real
    why = {(r.region, r.origin[:10]): r.reasons for r in c.itertuples()}
    assert len(c) == 5 * 93
    assert "holiday" in why["DE", "2026-04-09"]            # Good Friday 3 Apr in the context
    assert "holiday" in why["DE", "2026-03-12"]            # 8 Mar (BE, MV): DE touches them ...
    assert "holiday" not in why["TransnetBW", "2026-03-12"]  # ... TransnetBW (BW) does not
    assert "dst" in why["DE", "2026-04-02"]                # 29 Mar in the context
    assert "extreme" in why["TenneT", "2026-07-09"] and why["DE", "2026-07-09"] == ""
    assert "missing" in why["TenneT", "2026-09-10"]
    assert all(o[:10] <= "2026-11-27" for o in c["origin"])


def test_real_select_windows_balanced_and_reproducible(fake_real):
    from echo.real import REGIONS, select_windows, window_arrays
    data, c = fake_real
    w = select_windows(c, seed=0)
    assert w.equals(select_windows(c, seed=0))
    assert (w.groupby("region").size() == 20).all() and len(w) == 100
    assert set(w["origin"]).isdisjoint(set(c[c["reasons"] != ""]["origin"])) or \
        all(c.set_index(["region", "origin"]).loc[list(zip(w.region, w.origin)), "reasons"] == "")
    # 2 per cell where the cell has 2; two different ISO weeks whenever the cell allows it
    ok = c[c["reasons"] == ""]
    for (r, m), g in w.groupby(["region", "month"]):
        weeks = ok[(ok.region == r) & (ok.month == m)]["week"].nunique()
        assert g["week"].nunique() == min(len(g), weeks)
    ctx, truth = window_arrays(w, data)
    assert ctx.shape == (100, 192) and truth.shape == (100, 24)
    first = w.iloc[0]
    s = data[first.region]
    assert ctx[0][-1] == s.values[first.i0 - 1] and truth[0][0] == s.values[first.i0]
    assert s.index[first.i0].hour == 0 and s.index[first.i0].day_name() in ("Thursday", "Friday")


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


def test_run_with_given_clean_equals_the_synthetic_run():
    import pandas as pd
    from echo.baselines import batchify
    from echo.data import proportional_configs
    from echo.grid import run
    fcs = {"seasonal_naive": batchify(seasonal_naive, P), "seasonal_mean": batchify(seasonal_mean, P)}
    cfgs = proportional_configs(P, [("burst", 0.5), ("burst", 1.0)])
    old = pd.DataFrame(run(fcs, period=P, configs=cfgs, n_series=5))
    clean = np.array([make_series(C, P, seed=s) for s in range(5)])
    new = pd.DataFrame(run(fcs, period=P, configs=cfgs, clean=clean))
    pd.testing.assert_frame_equal(old, new)
    # the mad scale only changes the size of the anomaly: naive still copies it exactly
    mad = pd.DataFrame(run(fcs, period=P, configs=cfgs, clean=clean, sd_method="mad"))
    assert np.allclose(mad[(mad.model == "seasonal_naive") & (mad.k == 1)]["echo"], 1)


def test_real_A_verdict_rules():
    # classes against 0.3 from cluster CIs; Bolt small (synthetic "undecided") contradicts
    # only if its real CI is entirely below 0.3
    import pandas as pd
    from echo.real import real_A_verdict
    rng = np.random.default_rng(0)
    level = {"chronos_bolt_base": 0.6, "moirai_2_small": 0.5, "chronos_2": 0.45, "timesfm_2p5": 0.1,
             "tirex": 0.05, "chronos_bolt_small": 0.32}
    rows = [dict(model=m, sd_method="std", len_frac=0.5, amp=5, k=1, series=i, week=f"W{i // 3:02d}",
                 echo=v + rng.normal(0, 0.05)) for m, v in level.items() for i in range(60)]
    res, text, D = real_A_verdict(pd.DataFrame(rows))
    assert res["replicates"].all() and not res["contradicts"].any() and text.startswith("A REPLICATES")
    assert D["ci_lo"] > 0 and D["n_clusters"] == 20
    for r in rows:                      # Bolt small entirely below 0.3 -> contradicts -> A fails
        if r["model"] == "chronos_bolt_small":
            r["echo"] -= 0.15
    res, text, _ = real_A_verdict(pd.DataFrame(rows))
    assert res.set_index("model").loc["chronos_bolt_small", "contradicts"] and "NOT" in text


# ---------------------------------------------------------------- real-data pilot, experiment B

def _fake_B_windows(n=40, seed=0):
    """n fake windows: daily shape + a different level for each day (weekday / weekend) + noise;
    6 ISO-week clusters. Returns (windows, contexts (n, 192))."""
    import pandas as pd
    from echo.real import C, P
    rng = np.random.default_rng(seed)
    t = np.arange(C)
    day_level = rng.normal(0, 40, size=(n, C // P)).repeat(P, axis=1)
    ctx = 1000 + 100 * np.sin(2 * np.pi * (t % P) / P) + day_level + rng.normal(0, 5, (n, C))
    win = pd.DataFrame(dict(region="DE", origin=[f"o{i}" for i in range(n)],
                            weekday=["Thursday", "Friday"] * (n // 2) + ["Thursday"] * (n % 2),
                            week=[f"2026-W{i % 6:02d}" for i in range(n)]))
    return win, ctx


def _nan_aware_model(batch, h):
    """A deterministic fake TSFM that skips NaN: weighted per-hour mean of the last 3 days."""
    from echo.real import P
    x = np.asarray(batch, dtype=float)[:, -3 * P:].reshape(len(batch), 3, P)
    w = np.array([0.2, 0.3, 0.5])[None, :, None] * ~np.isnan(x)
    return (np.nansum(x * w, axis=1) / w.sum(axis=1))[:, :h]


def test_real_B_gate_on_fake_windows():
    # the linear baselines meet the exact (untreated) and per-window (nan_mask, seasonal_med3)
    # values, verdict cells + the exploratory arm of Amendment 2 (16 checks); the per-window
    # values really differ from 0 / 1 here (days differ), so the formulas matter
    import pandas as pd
    from echo.real import real_B_expected, real_B_gate, real_B_rows
    from echo.recurrence import h4_baselines
    win, ctx = _fake_B_windows()
    df = pd.DataFrame(real_B_rows(h4_baselines(24), win, ctx))
    gate = real_B_gate(df, ctx)
    assert len(gate) == 16 and gate["ok"].all(), gate
    exp = real_B_expected(ctx)
    assert np.abs(exp["seasonal_naive", "nan_mask", 1]).max() > 0.05
    assert np.abs(exp["seasonal_mean", "nan_mask", 8] - 1).max() > 0.005
    assert np.abs(exp["seasonal_naive", "seasonal_med3", 1]).max() > 0.05
    assert np.abs(exp["seasonal_mean", "nan_mask", 2] - 1 / 7).max() > 0.005


def test_real_B_explore_arm_is_outside_the_verdict():
    # the exploratory cells (m = 2, seasonal_med3) do not change the summary of the verdict cells;
    # the explore table has E1 / E2, the paired med3 − nan_mask difference and the weekday split
    import pandas as pd
    from echo.real import B_EXPLORE, real_B_explore, real_B_rows, real_B_summary
    from echo.recurrence import h4_baselines
    win, ctx = _fake_B_windows(n=20)
    df = pd.DataFrame(real_B_rows(h4_baselines(24), win, ctx))
    main = df[[(m, h) not in B_EXPLORE for m, h in zip(df.m, df.remedy)]]
    pd.testing.assert_frame_equal(real_B_summary(df), real_B_summary(main))
    ex = real_B_explore(df)
    assert set(ex.kind) == {"E", "med3 - nan_mask", "E1 med3 by origin"}
    r = ex[(ex.kind == "med3 - nan_mask") & (ex.model == "seasonal_naive") & (ex.cell == "E1")].iloc[0]
    g = df[(df.model == "seasonal_naive") & (df.m == 1)]
    assert r["mean"] == pytest.approx(g[g.remedy == "seasonal_med3"].echo.mean() - g[g.remedy == "nan_mask"].echo.mean())


def test_real_B_m1_untreated_equals_experiment_A():
    # m = 1 untreated is the cell burst P/2, 5σ, k = 1, σ std of experiment A, window by window
    import pandas as pd
    from echo.real import real_A_rows, real_B_gate, real_B_rows
    from echo.recurrence import h4_baselines
    win, ctx = _fake_B_windows(n=12)
    models = {**h4_baselines(24), "fake_tsfm": _nan_aware_model}
    a = pd.DataFrame(real_A_rows(models, win, ctx, np.zeros((len(ctx), 24))))
    b = pd.DataFrame(real_B_rows(models, win, ctx))
    gate = real_B_gate(b, ctx, a)
    same = gate[gate.check.str.startswith("m=1 untreated == A")]
    assert len(same) == len(models) and same["ok"].all() and (same["max_dev"] == 0).all(), same


def test_real_B_ratio_is_paired():
    # remedy = 0.9 × untreated on every window -> ratio 0.9 with a CI of zero width (same
    # clusters in numerator and denominator); K holds, F is reported
    import pandas as pd
    from echo.real import real_B_summary
    rng = np.random.default_rng(1)
    rows = []
    for i in range(30):
        e8 = rng.uniform(0.5, 1.5)
        for how, f in (("untreated", 1.0), ("nan_mask", 0.9), ("interp", 0.5)):
            for m, e in ((1, rng.normal(0, 0.05)), (8, e8 * f)):
                rows.append(dict(model="chronos_2", remedy=how, m=m, series=i, echo=e, week=f"W{i % 7}"))
    s = real_B_summary(pd.DataFrame(rows)).set_index("remedy")
    r = s.loc["nan_mask"]
    assert r["ratio8"] == pytest.approx(0.9) and r["ratio8_lo"] == pytest.approx(0.9) and r["ratio8_hi"] == pytest.approx(0.9)
    assert r["K"] and r["diff_interp"] == pytest.approx(0.4) and r["diff_lo"] == pytest.approx(0.4)


def test_real_B_verdict_rules():
    # Amendment 1, item 3: at most one applicable model failing -> replicates; two -> does not;
    # fewer than 3 applicable (E8 untreated < 0.5) -> inconclusive
    import pandas as pd
    from echo.real import B_NATIVE, real_B_verdict

    def summ(e8, ratio_lo, diff_lo):
        rows = []
        for k, m in enumerate(B_NATIVE):
            rows.append(dict(model=m, remedy="untreated", E8=e8[k]))
            rows.append(dict(model=m, remedy="nan_mask", E8=0.0, K_applies=e8[k] >= 0.5, ratio8=ratio_lo[k],
                             ratio8_lo=ratio_lo[k], diff_interp=diff_lo[k], diff_lo=diff_lo[k]))
        return pd.DataFrame(rows)
    ok, bad = [1] * 5, [0.9] * 5
    _, text = real_B_verdict(summ(ok, [0.85, 0.9, 0.7, 0.9, 0.9], [0.1] * 5))     # 1 fails (i)
    assert text.startswith("B REPLICATES")
    _, text = real_B_verdict(summ(ok, [0.85, 0.9, 0.7, 0.9, 0.9], [0.1, -0.01, 0.1, 0.1, 0.1]))   # 2 fail
    assert text.startswith("B does NOT replicate")
    res, text = real_B_verdict(summ([1, 1, 0.3, 0.2, 0.4], bad, [0.1] * 5))       # 2 applicable
    assert text.startswith("B is INCONCLUSIVE") and res["applicable"].sum() == 2
