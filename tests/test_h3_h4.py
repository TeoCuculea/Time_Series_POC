"""H3 (masking) and H4 (single vs. recurring events): repairs, repeated twins, the
theoretical baseline values, the summary and the decision rule (no GPU).

Run from the repo root:  python -m pytest -q
"""

import numpy as np
import pytest

from echo.data import layout, make_series


P, N_PER, L, OFF = 24, 8, 12, 5      # burst P/2 at offset 5, context of 8 periods
C = N_PER * P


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
