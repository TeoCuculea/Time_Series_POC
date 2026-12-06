"""EXPLORATORY, not pre-registered (added after the persistence results, 4 Dec 2026).

Why does the T5 echo in the phase window grow with the gap at P = 24 (0.15 / 0.16 /
0.27 / 0.23), the opposite of Bolt? Hypothesis: for T5 the gap is confounded with the
position of the window in the horizon (gap 0 -> steps 12–23, gap P/2 -> steps 0–11);
the 20 autoregressive sample paths spread out along the horizon, so their median
flattens a late bump. Test: the same persistence twins, with all 20 sampled paths
(--t5-samples)."""

import numpy as np

from .data import layout, make_series, make_twins
from .metrics import bootstrap_ci, group_seed


def t5_samples_test(samples, periods=(24, 48), amp=5, n_series=100, n_show=5, show_period=24,
                    n_periods_ctx=8):
    """Persistence twins of --persist (burst P/2, k = 1, gap = 0, P/8, P/4, P/2) through
    the raw T5 samples. samples(batch, h) -> (batch, n_samples, h).

    Per series: echo_median = phase-window mean of (median(anom) − median(clean)) / inj
    (the metric of persist_series/chronos_t5_small.csv), echo_mean = the same on the sample MEANS,
    sample_sd = phase-window mean of the SD across samples of the paired per-sample
    difference (anom_j − clean_j) / inj (paths are paired: the seed is reset per call).
    Returns (rows, show): show = the paths of the first n_show series at gap 0 and P/2
    (period show_period) for the figure."""
    rows, show = [], {}
    for P in periods:
        C, L = n_periods_ctx * P, P // 2
        clean = np.array([make_series(C, P, seed=s) for s in range(n_series)])
        s_c = samples(clean, P)                                # the clean twins: once per P
        for gap in (0, P // 8, P // 4, P // 2):
            off = P - L - gap
            start, lo, hi = layout(C, P, 1, off, L)
            tw = make_twins(clean, start, L, "burst", amp, lo, hi)
            s_a = samples(tw.anom, P)
            inj = tw.inj[:, None]
            d_med = (np.median(s_a, axis=1) - np.median(s_c, axis=1)) / inj
            d_mean = (s_a.mean(axis=1) - s_c.mean(axis=1)) / inj
            d_paths = (s_a - s_c) / inj[:, :, None]            # (n, samples, h)
            sd = d_paths.std(axis=1, ddof=1)
            for i in range(n_series):
                rows.append(dict(model="chronos_t5_small", period=P, L=L, offset=off, gap=gap, series=i,
                                 echo_median=d_med[i, lo:hi].mean(), echo_mean=d_mean[i, lo:hi].mean(),
                                 sample_sd=sd[i, lo:hi].mean()))
            if P == show_period and gap in (0, P // 2):
                show[f"P{P}_gap{gap}"] = dict(clean=s_c[:n_show], anom=s_a[:n_show], inj=tw.inj[:n_show],
                                              lo=lo, hi=hi)
    return rows, show


def t5_samples_summary(df, n_boot=5000):
    """Mean over series ± bootstrap 95% CI of echo_median, echo_mean and sample_sd, per P × gap
    (seed = group_seed(P, gap, metric))."""
    import pandas as pd
    out = []
    for (P, gap), g in df.groupby(["period", "gap"]):
        g = g.sort_values("series")
        row = dict(period=P, gap=gap, n=len(g))
        for col in ("echo_median", "echo_mean", "sample_sd"):
            lo, hi = bootstrap_ci(g[col].values, n_boot=n_boot, seed=group_seed(P, gap, col))
            row.update({col: g[col].mean(), f"{col}_lo": lo, f"{col}_hi": hi})
        out.append(row)
    return pd.DataFrame(out)


def save_show(show, path):
    """The paths for the figure -> .npz (keys '<case>__clean' / '__anom' / '__inj' / '__win')."""
    arrs = {}
    for case, v in show.items():
        arrs.update({f"{case}__clean": v["clean"], f"{case}__anom": v["anom"], f"{case}__inj": v["inj"],
                     f"{case}__win": np.array([v["lo"], v["hi"]])})
    np.savez_compressed(path, **arrs)


def load_show(path):
    z = np.load(path)
    cases = sorted({k.split("__")[0] for k in z.files}, key=lambda c: int(c.split("gap")[1]))
    return {c: dict(clean=z[f"{c}__clean"], anom=z[f"{c}__anom"], inj=z[f"{c}__inj"],
                    lo=int(z[f"{c}__win"][0]), hi=int(z[f"{c}__win"][1])) for c in cases}
