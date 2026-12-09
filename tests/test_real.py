"""Real-data pilot (docs/REAL_design.md) on fake hourly data: window filters, the balanced
sample, experiment A and B rules, gate B, the exploratory arm (no GPU, no data file).

Run from the repo root:  python -m pytest -q
"""

import numpy as np
import pytest

from echo.baselines import seasonal_mean, seasonal_naive
from echo.data import make_series


P, N_PER, L, OFF = 24, 8, 12, 5      # burst P/2 at offset 5, context of 8 periods
C = N_PER * P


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


# ---------------------------------------------------------------- exploratory: threshold sensitivity
def test_threshold_table_reproduces_the_classes_at_0_3():
    """threshold_sensitivity (exploratory) on the committed results: at 0.3 the pilot classes are those of
    verdict A (std and mad, same means and CIs) and the synthetic classes at P = 24 are A_SYNTH; every count row
    adds up its model rows; 3 thresholds; status exploratory everywhere."""
    import os
    import pandas as pd
    from echo.paths import read_results
    from echo.real import A_SYNTH, THRESHOLDS, threshold_sensitivity
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    t = threshold_sensitivity(read_results(os.path.join(root, "results", "real", "real_A")),
                              pd.read_csv(os.path.join(root, "results", "grid", "summary2_ci.csv")))
    assert (t.status == "exploratory").all() and set(t.threshold) == set(THRESHOLDS) == {0.2, 0.3, 0.4}
    mod = t[t.level == "model"]
    for sd, name in (("std", "real_A_verdict.csv"), ("mad", "real_A_verdict_mad.csv")):
        v = pd.read_csv(os.path.join(root, "results", "real", name))
        m = mod[(mod.source == f"real_{sd}") & (mod.threshold == 0.3)].merge(v, on="model")
        assert len(m) == len(v) == 6
        assert (m["class"] == m["real"]).all()
        assert (m.mean_x - m.mean_y).abs().max() < 1e-12 and (m.ci_lo_x - m.ci_lo_y).abs().max() < 1e-12
    syn = mod[(mod.source == "synthetic") & (mod.period == 24) & (mod.threshold == 0.3)].set_index("model")["class"]
    assert {m: syn[m] for m in A_SYNTH} == A_SYNTH
    for r in t[t.level == "count"].itertuples():
        g = mod[(mod.source == r.source) & (mod.period == r.period) & (mod.threshold == r.threshold)]
        assert (r.n_above, r.n_below, r.n_undecided, r.n_models) == (
            (g["class"] == "above").sum(), (g["class"] == "below").sum(), (g["class"] == "undecided").sum(), len(g))
