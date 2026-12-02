"""Control tests: persistence vs. phase copying, patch boundaries (--persist)."""

import numpy as np

from .data import layout, make_series, make_twins
from .metrics import split_q
from .models import Forecaster


def horizon_profile(forecaster: Forecaster, period, kind, L, offset, k=1, amp=5, n_series=100,
                    n_periods_ctx=8):
    """d(h) over the WHOLE horizon, for every series, not just the window mean.

    Returns a dict with:
      d    (n, h): (anom_median − clean_median) / injected deviation
      dw   (n, h): (anom_width − clean_width) / injected deviation, or None
      level (n,):  mean value of the CLEAN series under the anomaly
                   (< 0 = the anomaly falls on a "trough", > 0 = on a "peak")
      lo, hi:      the echo (phase) window in the horizon"""
    C, h = n_periods_ctx * period, period
    start, lo, hi = layout(C, period, k, offset, L)
    assert hi <= h and start + L <= C, "anomaly/window would be cut off"
    clean = np.array([make_series(C, period, seed=s) for s in range(n_series)])
    tw = make_twins(clean, start, L, kind, amp, lo, hi)
    med_c, q10_c, q90_c = split_q(forecaster(clean, h))
    med_a, q10_a, q90_a = split_q(forecaster(tw.anom, h))
    d = (med_a - med_c) / tw.inj[:, None]
    dw = None
    if q10_c is not None:
        dw = ((q90_a - q10_a) - (q90_c - q10_c)) / tw.inj[:, None]
    level = clean[:, start:start + L].mean(axis=1)
    return dict(d=d, dw=dw, level=level, lo=lo, hi=hi)


def persistence_test(forecasters: dict[str, Forecaster], periods=(24, 48), amp=5, n_series=100, n_periods_ctx=8):
    """Burst of P/2 at k=1, moved so that between its end and the origin
    there remain gap = 0, P/8, P/4, P/2 steps.

    - Phase copying: the effect moves together with the window [offset, offset+L)
      and has the same size at any gap.
    - Persistence (the model continues the last values): the effect stays at the
      start of the horizon and shrinks as the gap grows.
    Returns (per-series rows, mean d(h) curves)."""
    series_rows, curve_rows = [], []
    for P in periods:
        L = P // 2
        for gap in (0, P // 8, P // 4, P // 2):
            off = P - L - gap
            for name, f in forecasters.items():
                r = horizon_profile(f, P, "burst", L, off, k=1, amp=amp, n_series=n_series,
                                    n_periods_ctx=n_periods_ctx)
                d, dw = r["d"], r["dw"]
                early = max(1, P // 8)
                for i in range(n_series):
                    series_rows.append(dict(
                        test="distance", model=name, period=P, L=L, offset=off, gap=gap,
                        series=i, level=r["level"][i],
                        echo_phase=d[i, off:off + L].mean(),   # phase window
                        echo_start=d[i, :L].mean(),            # first L steps
                        echo_early=d[i, :early].mean(),        # first P/8 steps
                        dw_phase=np.nan if dw is None else dw[i, off:off + L].mean()))
                se = d.std(axis=0, ddof=1) / np.sqrt(n_series)
                for hh in range(P):
                    curve_rows.append(dict(
                        model=name, period=P, L=L, offset=off, gap=gap, h=hh,
                        d_mean=d[:, hh].mean(), d_se=se[hh],
                        dw_mean=np.nan if dw is None else dw[:, hh].mean()))
    return series_rows, curve_rows


def patch_test(forecasters: dict[str, Forecaster], periods=(24, 48), amp=5, n_series=100, shifts=range(-3, 4),
               n_periods_ctx=8):
    """Burst of P/2 at k=1, with the base offset (P/5) shifted by −3..+3 steps.

    If the echo were tied to the boundaries between patches (16 steps for
    Chronos), it should jump abruptly at certain offsets. Note: the boundaries
    are the same for all series, so they cannot explain differences between
    series; those come from the phase (see the level column)."""
    rows = []
    for P in periods:
        L, base = P // 2, round(0.2 * P)
        for sh in shifts:
            off = base + sh
            C = n_periods_ctx * P
            start = C - P + off
            for name, f in forecasters.items():
                r = horizon_profile(f, P, "burst", L, off, k=1, amp=amp, n_series=n_series,
                                    n_periods_ctx=n_periods_ctx)
                for i in range(n_series):
                    rows.append(dict(
                        test="patch", model=name, period=P, L=L, offset=off, shift=sh,
                        start_mod16=start % 16, series=i, level=r["level"][i],
                        echo_phase=r["d"][i, off:off + L].mean()))
    return rows
