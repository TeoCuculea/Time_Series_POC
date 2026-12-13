"""Illustrative figure for the presentation, from the SMARD data (50Hertz); not in the docx, not checked by
check_doc_numbers, writes nothing to results/.

  panel 1: the real hourly load over 14 days (the daily pattern), ending with the window's forecast day;
  panel 2: one window of pilot A (docs/REAL_design.md): the clean context and the same context with the
           anomaly of the pilot (burst P/2 = hours 05-16 of the last context day, 5σ, σ = std of the
           context, k = 1), and the 24 h forecasts with their 10-90% interval, Chronos-Bolt small and TiRex.
  The console shows the echo of that window next to its row in results/real/real_A/.

The window: among the 20 pilot windows of 50Hertz (σ std, burst P/2, 5σ, k = 1), the one whose echoes are
closest to the pilot means of both models (sum of |echo − mean|), read from results/real/real_A/.

Run from the repo root, in .venv (GPU if available), after python scripts/fetch_smard.py:
    python scripts/plot_real_example.py [--origin "2026-07-16 00:00"] [--out PATH]
"""

import argparse
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

REGION = "50Hertz"
MODELS = ("chronos_bolt_small", "tirex")       # the 2 models shown, in this order
CELL = dict(sd_method="std", len_frac=0.5, amp=5, k=1)   # the pilot A cell of the verdict
OUT = "figures/examples/real_monitoring_example.png"


def pick_window(rows):
    """Origin of the 50Hertz window whose echoes are closest to the pilot means (all regions) of MODELS."""
    sel = np.ones(len(rows), bool)
    for c, v in CELL.items():
        sel &= rows[c].values == v
    cell = rows[sel]
    means = cell.groupby("model")["echo"].mean()
    w = cell[cell.region == REGION].pivot_table(index="origin", columns="model", values="echo")
    dist = sum((w[m] - means[m]).abs() for m in MODELS)
    return dist.idxmin(), w, means


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--origin", help='forecast origin of a 50Hertz pilot window, e.g. "2026-07-16 00:00" '
                                     "(default: the rule above)")
    ap.add_argument("--out", default=OUT, help=f"output PNG (default {OUT})")
    a = ap.parse_args()
    os.chdir(ROOT)
    t0 = time.time()

    import torch
    from echo.cli import real_windows_ctx
    from echo.data import layout, make_twins
    from echo.metrics import echo_ratio, split_q
    from echo.models import LABEL, make_chronos, make_tirex, BY_KEY
    from echo.paths import read_results
    from echo.real import A_CONFIGS, C, P, load_region

    rows = read_results("real_A", MODELS)
    origin, w, means = pick_window(rows)
    origin = a.origin or origin
    win, ctx = real_windows_ctx()                     # the 100 pilot windows, checked against real_windows.csv
    i = int(np.flatnonzero((win.region == REGION).values & (win.origin == origin).values)[0])
    cfg = next(c for c in A_CONFIGS if c.L == P // 2)
    start, lo, hi = layout(C, P, CELL["k"], cfg.offset, cfg.L)
    # all 100 windows, as in the pilot (grid.run): the model sees the same batches (clean 100, anomalous 100)
    tw = make_twins(ctx, start, cfg.L, cfg.kind, CELL["amp"], lo, hi, CELL["sd_method"], P)
    print(f"window: {REGION}, forecast day {origin[:10]} ({win.weekday.iloc[i]}), ISO week {win.week.iloc[i]}; "
          f"anomaly: burst of {cfg.L} h (hours {cfg.offset:02d}-{cfg.offset + cfg.L - 1:02d} of the last context "
          f"day), {CELL['amp']}σ, σ = std of the context")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    models = {MODELS[0]: make_chronos(BY_KEY["small"].chronos_id, device=device),
              MODELS[1]: make_tirex(device=device)}
    fc = {}
    for name, f in models.items():
        (mc, qc10, qc90), (ma, qa10, qa90) = split_q(f(tw.clean, P)), split_q(f(tw.anom, P))
        med, q10, q90 = (np.stack([x[i], y[i]]) for x, y in ((mc, ma), (qc10, qa10), (qc90, qa90)))
        e, _, ctrl = echo_ratio(med[1], med[0], lo, hi, tw.inj[i])
        r = rows[(rows.model == name) & (rows.region == REGION) & (rows.origin == origin)]
        for c, v in CELL.items():
            r = r[r[c] == v]
        csv = f"{r.echo.iloc[0]:.4f}" if len(r) else "n/a"
        print(f"  {LABEL[name]:20s} echo = {e:.4f} (control {ctrl:.4f})  | results/real/real_A/{name}.csv: {csv}"
              f"  | pilot mean {means[name]:.3f}")
        fc[name] = (med, q10, q90, e)

    s = load_region(REGION)
    out = plot(s, win, i, tw.clean[i], tw.anom[i], start, cfg.L, lo, hi, fc, LABEL, a.out)
    print(f"saved: {out}  ({time.time() - t0:.0f} s on {device})")


def plot(s, win, i, clean, anom, start, L, lo, hi, fc, LABEL, out):
    """Panel 1 on top (14 days of load), panel 2 below (the window, one plot per model). Values in GWh."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    from echo.plots.common import C_ANOM, C_CLEAN, C_INK, C_MUTED, _style, save_fig
    from echo.real import C, P

    i0 = int(win.i0.iloc[i])
    t = s.index
    fig = plt.figure(figsize=(12, 7.6))
    gs = fig.add_gridspec(2, 2, height_ratios=(1, 1.25), hspace=0.42, wspace=0.08)

    # panel 1: 14 days ending with the forecast day; the context and the forecast day shaded
    ax = fig.add_subplot(gs[0, :])
    a0, a1 = i0 - 13 * P, i0 + P
    ax.plot(t[a0:a1], s.values[a0:a1] / 1000, color=C_CLEAN, lw=1.5)
    ax.axvspan(t[i0 - C], t[i0], color=C_MUTED, alpha=0.08, lw=0)
    ax.axvspan(t[i0], t[a1 - 1], color=C_ANOM, alpha=0.10, lw=0)
    top = ax.get_ylim()[1]
    note = dict(textcoords="offset points", color=C_MUTED, fontsize=8, va="top")
    ax.annotate("context of the window (8 days)", (t[i0 - C], top), xytext=(4, -3), ha="left", **note)
    ax.annotate("forecast day", (t[i0], top), xytext=(4, -3), ha="left", **note)
    ax.set_ylabel("load (GWh per hour)", fontsize=9, color=C_MUTED)
    ax.set_title(f"1. Real hourly load, {s.name} (SMARD, series 410), "
                 f"{t[a0]:%d %b} – {t[a1 - 1]:%d %b %Y}", loc="left", fontsize=11, color=C_INK)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%a\n%d %b", tz=t.tz))
    _style(ax)

    # panel 2: last 3 context days + the forecast day, per model
    show = 3 * P
    tc = t[i0 - show:i0]
    tf = t[i0:i0 + P]
    axes = [fig.add_subplot(gs[1, 0])]
    axes.append(fig.add_subplot(gs[1, 1], sharey=axes[0]))
    for ax, (name, (med, q10, q90, e)) in zip(axes, fc.items()):
        ax.plot(tc, anom[-show:] / 1000, color=C_ANOM, lw=2, label="context with the anomaly")
        ax.plot(tc, clean[-show:] / 1000, color=C_CLEAN, lw=2, label="clean context (real)")
        for j, col, lbl in ((1, C_ANOM, "forecast, with the anomaly"), (0, C_CLEAN, "forecast, clean")):
            ax.fill_between(tf, q10[j] / 1000, q90[j] / 1000, color=col, alpha=0.15, lw=0)
            ax.plot(tf, med[j] / 1000, color=col, lw=2, ls="--", label=lbl)
        ax.fill_between([], [], [], color=C_MUTED, alpha=0.25, lw=0, label="10–90% interval")
        ta = t[i0 - C + start]
        ax.axvspan(ta, t[i0 - C + start + L - 1], color=C_ANOM, alpha=0.12, lw=0)
        ax.axvspan(tf[lo], tf[hi - 1], facecolor="none", edgecolor=C_MUTED, hatch="///", lw=0, alpha=0.5)
        ax.axvline(t[i0], color=C_MUTED, lw=1)
        ax.set_title(f"2. {LABEL[name]}  |  echo = {e:.2f}", loc="left", fontsize=11, color=C_INK)
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%a %H:%M", tz=t.tz))
        ax.tick_params(axis="x", labelrotation=0)
        _style(ax)
    for ax in axes:
        top = ax.get_ylim()[1]
        ax.annotate(f"anomaly\n{t[i0 - C + start]:%a %H:%M}–{t[i0 - C + start + L - 1]:%H:%M}",
                    (t[i0 - C + start], top), xytext=(-3, -3), ha="right", **note)
        ax.annotate("echo window", (tf[lo], top), xytext=(3, -3), ha="left", **note)
        ax.set_xticks(pd.date_range(tc[0], tf[-1], freq="12h"))
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%a\n%H:%M", tz=t.tz))
    axes[1].tick_params(labelleft=False)
    axes[0].set_ylabel("load (GWh per hour)", fontsize=9, color=C_MUTED)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=5, frameon=False, fontsize=9)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.95, bottom=0.12)
    save_fig(fig, out)
    plt.close(fig)
    return out


if __name__ == "__main__":
    main()
