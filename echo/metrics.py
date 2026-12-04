"""Metrics: echo, interval width, interval exceedance, bootstrap."""

import numpy as np


def echo_ratio(fc_anom, fc_clean, echo_lo, echo_hi, inj_mean):
    """Echo ratio over the expected window + the same computation outside it.

    Returns three numbers:
      in_win  - SIGNED mean inside the window (positive = the model copies the anomaly)
      in_abs  - mean of ABSOLUTE values inside the window. If in_abs is large but
                in_win ~0, the model was affected, but the upward and downward
                deviations cancelled out on average.
      out_win - mean absolute value OUTSIDE the window (control), ideally ~0.
                If large, the anomaly corrupted the whole forecast, not just its
                phase ("general contamination", not "echo").
    """
    d = (fc_anom - fc_clean) / inj_mean
    in_win = d[echo_lo:echo_hi].mean()
    in_abs = np.abs(d[echo_lo:echo_hi]).mean()
    mask = np.ones_like(d, dtype=bool)
    mask[echo_lo:echo_hi] = False
    # if the window covers the whole horizon (anomaly as long as the period),
    # nothing is left for the control -> NaN, not a mean over zero points
    out_win = np.abs(d[mask]).mean() if mask.any() else np.nan
    return in_win, in_abs, out_win


def width_change(lo_a, hi_a, lo_c, hi_c, echo_lo, echo_hi, inj_mean):
    """How wide the q0.1–q0.9 interval is with the anomaly vs. the clean twin.

    Returns 4 numbers, each inside the echo window (in) and outside it (out):
      ratio_in / ratio_out: width_with_anomaly / clean_width. 1 = unchanged,
          1.3 = interval 30% wider. Depends on how narrow the clean twin was:
          on low-noise series, the ratio easily comes out large.
      abs_in / abs_out: (width_with_anomaly − clean_width) / injected deviation.
          Same scale as the echo: 1 = the interval widened by the anomaly size."""
    w_a, w_c = hi_a - lo_a, hi_c - lo_c
    mask = np.zeros_like(w_a, dtype=bool)
    mask[echo_lo:echo_hi] = True
    has_out = (~mask).any()
    ratio_in = w_a[mask].mean() / w_c[mask].mean()
    ratio_out = w_a[~mask].mean() / w_c[~mask].mean() if has_out else np.nan
    abs_in = (w_a - w_c)[mask].mean() / inj_mean
    abs_out = (w_a - w_c)[~mask].mean() / inj_mean if has_out else np.nan
    return ratio_in, ratio_out, abs_in, abs_out


def split_q(fc):
    """Split a model's output into (median, q0.1, q0.9).

    Baselines give a single value per step (2D array), so they have no
    interval: then q0.1 and q0.9 are None. TSFMs give 3D (..., 3)."""
    fc = np.asarray(fc)
    if fc.ndim == 3:
        return fc[..., 1], fc[..., 0], fc[..., 2]
    return fc, None, None


def group_seed(*key):
    """Bootstrap seed of one group, computed from the group's key (model, P, amp, ...).

    The same group always gets the same seed, whatever the order of the groups
    or of the rows. Numbers are normalized first (np.int64(24) -> 24, 5.0 -> 5),
    so int / float columns give the same seed."""
    import zlib
    parts = []
    for v in key:
        v = v.item() if hasattr(v, "item") else v
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        parts.append(str(v))
    return zlib.crc32("|".join(parts).encode("utf-8"))


def bootstrap_ci(x, n_boot=5000, level=0.95, seed=0):
    """Percentile confidence interval for the mean of x.

    Resamples n values from x with replacement n_boot times, computes the mean
    each time and takes the 2.5% / 97.5% quantiles of these means.
    seed: use group_seed(...) and pass x sorted by series, so that the interval
    depends only on the group."""
    x = np.asarray(x, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), size=(n_boot, len(x)))
    means = x[idx].mean(axis=1)
    a = (1 - level) / 2
    return np.quantile(means, a), np.quantile(means, 1 - a)


def cluster_bootstrap_ci(x, clusters, n_boot=5000, level=0.95, seed=0):
    """Percentile CI for the mean of x, resampling whole clusters (e.g. ISO weeks).

    Draws len(unique clusters) clusters with replacement, n_boot times; each draw's
    mean = sum of the drawn clusters' values / their number of rows. Clusters are
    taken in sorted order, so with one row per cluster (and x sorted by cluster) this
    is exactly bootstrap_ci."""
    x = np.asarray(x, dtype=float)
    ids, inv = np.unique(np.asarray(clusters), return_inverse=True)
    sums = np.bincount(inv, weights=x, minlength=len(ids))
    cnts = np.bincount(inv, minlength=len(ids)).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ids), size=(n_boot, len(ids)))
    means = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    a = (1 - level) / 2
    return np.quantile(means, a), np.quantile(means, 1 - a)


def mean_ci_table(df, keys, metric, geometric=False, cluster=None):
    """Mean + bootstrap CI of `metric` for every group of `keys` (one row per group).

    Rows sorted by series inside each group; seed = group_seed(*group, metric).
    geometric=True: geometric mean and CI on the log scale (for width ratios).
    cluster: column name (e.g. "week") -> cluster bootstrap (cluster_bootstrap_ci) and
    an extra column n_clusters; None (default) = plain bootstrap over rows.
    Columns: keys, metric, mean, ci_lo, ci_hi, n [, n_clusters]."""
    import pandas as pd
    rows = []
    for key, g in df.groupby(keys):
        g = g.sort_values("series").dropna(subset=[metric])
        x = g[metric].values
        if not len(x):
            continue                       # e.g. baselines have no interval
        seed = group_seed(*key, metric)
        v = np.log(x) if geometric else x
        if cluster is None:
            lo, hi = bootstrap_ci(v, seed=seed)
        else:
            lo, hi = cluster_bootstrap_ci(v, g[cluster].values, seed=seed)
        m = v.mean()
        if geometric:
            m, lo, hi = np.exp(m), np.exp(lo), np.exp(hi)
        row = dict(zip(keys, key), metric=metric, mean=m, ci_lo=lo, ci_hi=hi, n=len(x))
        if cluster is not None:
            row["n_clusters"] = g[cluster].nunique()
        rows.append(row)
    return pd.DataFrame(rows)


def exceedance(clean_ctx, anom_ctx, start, L):
    """How far the anomaly leaves the [min, max] range of the CLEAN context.

    Returns (exceed_frac, exceed_max):
      exceed_frac - fraction of the anomaly's L points that lie outside the
                    range (0 = the whole anomaly looks "plausible")
      exceed_max  - the largest exceedance, in standard deviations of the
                    series (0 if it does not leave the range at all)"""
    lo, hi, sd = clean_ctx.min(), clean_ctx.max(), clean_ctx.std()
    seg = anom_ctx[start:start + L]
    out = np.maximum(np.maximum(seg - hi, 0), np.maximum(lo - seg, 0))
    return (out > 0).mean(), out.max() / sd
