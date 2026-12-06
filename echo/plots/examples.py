"""One series per model: forecasts, interval, d(h) (plot; figures/examples/)."""

import numpy as np

from ..data import inject, layout, make_series
from ..metrics import echo_ratio, split_q
from ..models import Forecaster
from ..paths import fig_path
from .common import C_ANOM, C_CLEAN, C_GRID, C_INK, C_MUTED, save_fig


def plot_one(forecaster: Forecaster, name, period=24, n_periods_ctx=8, kind="spike", amp=5,
             k=1, offset=5, burst_len=6, seed=0, show_periods=3, out=None):
    """A clean series vs. its anomalous twin + the anomaly's effect on the forecast.

    Top: the context (solid line) and the forecast (dashed) for both versions.
    Bottom: forecast difference / injected deviation = what echo_ratio() averages.
    """
    import os
    import matplotlib
    matplotlib.use("Agg")            # save straight to file, no window
    import matplotlib.pyplot as plt

    # [A] Data: exactly the same functions as in run(), for a single series
    C, h = n_periods_ctx * period, period
    L = 1 if kind == "spike" else burst_len
    start, lo, hi = layout(C, period, k, offset, L)
    clean = make_series(C, period, seed=seed)
    anom = inject(clean, start, L, kind, amp)
    inj = (anom[start:start + L] - clean[start:start + L]).mean()
    med, q10, q90 = split_q(forecaster(np.array([clean, anom]), h))  # batch of 2
    fc_c, fc_a = med
    r_in, r_abs, r_out = echo_ratio(fc_a, fc_c, lo, hi, inj)

    # [B] Time axis: 0..C-1 = context, C..C+h-1 = horizon.
    #     Only the last periods of the context are shown (at least k+1, so the anomaly is visible).
    t_ctx, t_fc = np.arange(C), np.arange(C, C + h)
    x0 = C - max(show_periods, k + 1) * period

    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(11, 6.5),
                                   gridspec_kw=dict(height_ratios=[2.2, 1]))

    # [C] Top panel: series and forecasts. Orange is drawn first,
    #     so that blue covers it where the two coincide.
    ax1.plot(t_ctx[x0:], anom[x0:], color=C_ANOM, lw=2, label="series with anomaly")
    ax1.plot(t_ctx[x0:], clean[x0:], color=C_CLEAN, lw=2, label="clean series")
    ax1.plot(t_fc, fc_a, color=C_ANOM, lw=2, ls="--")
    ax1.plot(t_fc, fc_c, color=C_CLEAN, lw=2, ls="--")
    ax1.plot([], [], color=C_MUTED, lw=2, ls="--", label="forecast (median)")  # legend only
    if q10 is not None:
        # q0.1–q0.9 band: how certain the model is (only TSFMs have it)
        for i, color in ((1, C_ANOM), (0, C_CLEAN)):
            ax1.fill_between(t_fc, q10[i], q90[i], color=color, alpha=0.18, lw=0)
        ax1.fill_between([], [], [], color=C_MUTED, alpha=0.25, lw=0,
                         label="q0.1–q0.9 interval")

    # [D] Markers: anomaly band, echo window (hatched), forecast origin
    ax1.axvspan(start - 0.5, start + L - 0.5, color=C_ANOM, alpha=0.15, lw=0)
    for ax in (ax1, ax2):
        ax.axvspan(C + lo - 0.5, C + hi - 0.5, facecolor="none", edgecolor=C_MUTED,
                   hatch="///", lw=0, alpha=0.5)
        ax.axvline(C - 0.5, color=C_MUTED, lw=1)
    ytop, ybot = ax1.get_ylim()[1], ax1.get_ylim()[0]
    note = dict(textcoords="offset points", color=C_MUTED, fontsize=9)
    ax1.annotate("anomaly", (start, ytop), xytext=(0, -2), ha="center", va="top", **note)
    ax1.annotate("echo window", (C + (lo + hi) / 2, ytop), xytext=(0, -2),
                 ha="center", va="top", **note)
    ax1.annotate("forecast origin", (C - 0.5, ybot), xytext=(-4, 4),
                 ha="right", va="bottom", **note)
    ax1.set_ylabel("value")
    ax1.set_title(f"{name}  |  {kind}, {amp}σ, k={k}, P={period}, series {seed}  |  "
                  f"echo = {r_in:.2f}, echo_abs = {r_abs:.2f}, control = {r_out:.2f}",
                  loc="left", fontsize=10, color=C_INK)

    # [E] Bottom panel: the normalized difference, read directly as an echo ratio
    d = (fc_a - fc_c) / inj
    for y, lbl in ((1, "full copy (1)"), (0, "no trace (0)")):
        ax2.axhline(y, color=C_MUTED, lw=1, ls=":")
        ax2.annotate(lbl, (x0, y), xytext=(2, 2), textcoords="offset points",
                     fontsize=8, color=C_MUTED)
    ax2.plot(t_fc, d, color=C_INK, lw=2, marker="o", ms=4)
    ax2.set_ylabel("Δ forecast /\ninjected deviation", fontsize=9)
    ax2.set_xlabel("time step")
    ax2.set_ylim(min(-0.2, d.min() - 0.1), max(1.2, d.max() + 0.1))
    ax2.set_xlim(x0, C + h)

    # [F] Style: subtle axes and grid, legend below the figure, save PNG
    for ax in (ax1, ax2):
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(C_MUTED)
        ax.tick_params(colors=C_MUTED, labelsize=8)
        ax.grid(axis="y", color=C_GRID, lw=0.8)
        ax.set_axisbelow(True)
    fig.legend(*ax1.get_legend_handles_labels(), loc="lower center", ncol=4,
               frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 1))     # room at the bottom for the legend
    out = out or fig_path("examples", f"one_{name}_P{period}_{kind}L{L}_k{k}_amp{amp}_s{seed}.png")
    save_fig(fig, out)
    plt.close(fig)
    return out, r_in, r_abs, r_out
