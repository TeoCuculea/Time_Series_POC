"""Command-line helpers: option meanings, the typical series and explain forecasts,
--concat-grid2, the T5 samples test with a fake sampler (no GPU).

Run from the repo root:  python -m pytest -q
"""

import numpy as np
import pytest

from echo.baselines import seasonal_naive


P, N_PER, L, OFF = 24, 8, 12, 5      # burst P/2 at offset 5, context of 8 periods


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
