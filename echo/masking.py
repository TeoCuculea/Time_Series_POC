"""H3 (masking the anomaly) and the cost of a false alarm (--h3, --maskcost)."""

import numpy as np

from .data import layout, make_series, make_twins, proportional_configs, repair
from .metrics import echo_ratio, group_seed, split_q, width_change
from .models import Forecaster


# The H3 repairs (see data.repair), 5 values: untreated = anomaly left in place,
# nan_mask, interp = linear interpolation, seasonal = copy of the previous period,
# nan_mask_center50 = NaN on the central half
H3_VARIANTS = ("untreated", "nan_mask", "interp", "seasonal", "nan_mask_center50")


def h3_test(forecasters: dict[str, Forecaster], periods=(24, 48), amps=(3, 5, 10), ks=(1, 2), n_series=100,
            frac=0.5, kind="burst", n_periods_ctx=8):
    """Echo after each kind of repair, on the P/2 burst (offset P/5).

    For every series, compares the forecast of the repaired series with the
    forecast of the UNTOUCHED clean twin (no NaN), normalized by the injected anomaly."""
    rows = []
    for P in periods:
        cfg = proportional_configs(P, [(kind, frac)])[0]
        L, off = cfg.L, cfg.offset
        C = n_periods_ctx * P
        for amp in amps:
            for k in ks:
                start, lo, hi = layout(C, P, k, off, L)
                clean = np.array([make_series(C, P, seed=s) for s in range(n_series)])
                tw = make_twins(clean, start, L, kind, amp, lo, hi)
                inj = tw.inj
                for name, f in forecasters.items():
                    med_c, q10_c, q90_c = split_q(f(clean, P))
                    for how in H3_VARIANTS:
                        rep = np.array([repair(y, start, L, how, P) for y in tw.anom])
                        med_a, q10_a, q90_a = split_q(f(rep, P))
                        for i in range(n_series):
                            e, _, ctrl = echo_ratio(med_a[i], med_c[i], lo, hi, inj[i])
                            # baselines have no quantiles: no interval width
                            w = (width_change(q10_a[i], q90_a[i], q10_c[i], q90_c[i], lo, hi, inj[i])[2]
                                 if q10_a is not None else np.nan)
                            rows.append(dict(model=name, period=P, L=L, offset=off, amp=amp,
                                             k=k, variant=how, series=i, echo=e,
                                             control=ctrl, width_abs_in=w))
    return rows


def h3_summary(df, n_boot=2000, min_base=0.2):
    """Mean echo per variant + reduction relative to 'untreated', with bootstrap CI.

    reduction = 1 − repaired_echo / untreated_echo (on means). The
    bootstrap resamples the same series for both variants (paired data), with
    seed = group_seed(model, P, amp, k, variant).
    valid = the untreated echo is at least min_base; otherwise the ratio has a
    denominator near 0 and means nothing, so reduction / red_lo / red_hi are NaN."""
    import pandas as pd
    out = []
    for (m, P, amp, k), g in df.groupby(["model", "period", "amp", "k"]):
        base = g[g["variant"] == "untreated"].sort_values("series")["echo"].values
        for how in H3_VARIANTS:
            v = g[g["variant"] == how].sort_values("series")["echo"].values
            red = 1 - v.mean() / base.mean()
            rng = np.random.default_rng(group_seed(m, P, amp, k, how))
            idx = rng.integers(0, len(v), size=(n_boot, len(v)))
            reds = 1 - v[idx].mean(axis=1) / base[idx].mean(axis=1)
            valid = bool(base.mean() >= min_base)
            nan_if = (lambda x: x) if valid else (lambda x: np.nan)
            out.append(dict(model=m, period=P, amp=amp, k=k, variant=how,
                            echo=v.mean(), reduction=nan_if(red),
                            red_lo=nan_if(np.quantile(reds, 0.025)),
                            red_hi=nan_if(np.quantile(reds, 0.975)), valid=valid))
    return pd.DataFrame(out)


def mask_cost_test(forecasters: dict[str, Forecaster], periods=(24, 48), ks=(1, 2), n_series=100, frac=0.5,
                   fills=("nan_mask", "interp", "seasonal"), n_periods_ctx=8):
    """Cost of a false alarm: we "repair" a NORMAL segment of length P/2.

    On the clean twin, at the same position as in H3 (offset P/5), we compare
    the forecast of the full series with the forecast after each way of filling
    the gap (see repair(): nan_mask = NaN, interp = straight line, seasonal = y[t−P]),
    against the series' real future:
      mae_full / mae_<fill>     - mean absolute error over the whole horizon
      width_full / width_<fill> - mean width of the q0.1–q0.9 interval
    The real future comes from the same series generated longer (the same seed
    gives the same first C values, verified)."""
    rows = []
    for P in periods:
        cfg = proportional_configs(P, [("burst", frac)])[0]
        L, off = cfg.L, cfg.offset
        C = n_periods_ctx * P
        full = np.array([make_series(C + P, P, seed=s) for s in range(n_series)])
        ctx, truth = full[:, :C], full[:, C:]
        for k in ks:
            start, lo, hi = layout(C, P, k, off, L)
            filled = {how: np.array([repair(y, start, L, how, P) for y in ctx]) for how in fills}
            for name, f in forecasters.items():
                med_f, q10_f, q90_f = split_q(f(ctx, P))
                out = {how: split_q(f(x, P)) for how, x in filled.items()}
                for i in range(n_series):
                    row = dict(model=name, period=P, k=k, series=i,
                               mae_full=np.abs(med_f[i] - truth[i]).mean(),
                               width_full=(q90_f[i] - q10_f[i]).mean())
                    for how, (med, q10, q90) in out.items():
                        row[f"mae_{how}"] = np.abs(med[i] - truth[i]).mean()
                        row[f"width_{how}"] = (q90[i] - q10[i]).mean()
                    rows.append(row)
    return rows


def h3_reference(periods=(24, 48), amps=(3, 5, 10), ks=(1,), n_series=100):
    """H3 rows of seasonal_naive (CPU, deterministic), as a reference for the H3 figure.

    Same series and repairs as h3_test; seasonal_naive takes no NaN, so its nan_mask /
    nan_mask_center50 echo is NaN (no marker in the figure)."""
    from .baselines import batchify, seasonal_naive
    rows = []
    for P in periods:            # the baseline depends on P: one call per period
        rows += h3_test({"seasonal_naive": batchify(seasonal_naive, P)}, periods=(P,), amps=amps, ks=ks,
                        n_series=n_series)
    return rows
