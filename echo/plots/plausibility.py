"""Plausibility B: position in the cycle, within / beyond the range, dose-response (plaus)."""

import numpy as np

from ..paths import fig_path
from ..plausibility import AMP_BINS, position_r2, upward_rows
from .common import C_ANOM, C_CLEAN, C_GRID, C_INK, C_MUTED, H1_THRESHOLD, TSFM_STYLE, save_fig


# Anomaly position in the cycle (label column of the plausibility rows): light -> dark blue
POS_RAMP = {"trough": "#86b6ef", "slope": "#2a78d6", "peak": "#0d366b"}


def plot_plausibility(df, min_amp=0.5, out_pos=fig_path("plausibility", "plaus_positions.png"),
                      out_dose=fig_path("plausibility", "plaus_dose.png")):
    """(a) echo at the 8 points of the cycle: in vs out, upward burst and drop.
    (b) dose–response: echo vs. the multiple of a_in (the vertical line = the threshold)."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    models = [m for m in TSFM_STYLE if m in set(df["model"])]
    periods = sorted(df["period"].unique())
    up = df[df["a_in"] >= min_amp]
    dn = df[df["d_in"] >= min_amp]

    def style(ax, r, c, xlabel):
        ax.axhline(0, color=C_MUTED, lw=0.8)
        ax.axhline(H1_THRESHOLD, color=C_INK, lw=1, ls="--")
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(C_MUTED)
        ax.tick_params(colors=C_MUTED, labelsize=7)
        ax.grid(axis="y", color=C_GRID, lw=0.6)
        ax.set_axisbelow(True)
        if c == 0:
            ax.set_ylabel(f"echo, P={periods[r]}", fontsize=9)
        if r == len(periods) - 1:
            ax.set_xlabel(xlabel, fontsize=8)

    # (a) the positions
    fig, axes = plt.subplots(len(periods), len(models), figsize=(3.1 * len(models), 3.2 * len(periods)),
                             sharey=True, squeeze=False)
    series_def = [("in_range", up, C_CLEAN, "-", "upward, within range"),
                  ("out_range", up, C_ANOM, "-", "upward, beyond range"),
                  ("drop_in", dn, C_CLEAN, "--", "drop, within range"),
                  ("drop_out", dn, C_ANOM, "--", "drop, below range")]
    for r, P in enumerate(periods):
        for c, m in enumerate(models):
            ax = axes[r, c]
            for vname, src, col, ls, lbl in series_def:
                g = src[(src["model"] == m) & (src["period"] == P) & (src["variant"] == vname)]
                s = g.groupby("pos")["echo"].agg(["mean", "sem"])
                ax.fill_between(s.index, s["mean"] - 1.96 * s["sem"], s["mean"] + 1.96 * s["sem"],
                                color=col, alpha=0.15, lw=0)
                ax.plot(s.index, s["mean"], color=col, ls=ls, lw=2, marker="o", ms=3, label=lbl)
            lv = df[(df["period"] == P) & (df["model"] == m)].groupby("pos")["level"].mean()
            ax.set_xticks(lv.index)
            ax.set_xticklabels([f"{j}\n{v:.1f}" for j, v in lv.items()])
            ax.set_title(TSFM_STYLE[m][0], fontsize=9, color=C_INK, loc="left")
            style(ax, r, c, "point in the cycle\n(level: 0 = trough, 1 = peak)")
    fig.suptitle("Echo by the anomaly's position in the cycle: within vs. beyond range "
                 "(P/2 burst, k=1, mean ± 95% CI)", fontsize=11, color=C_INK, x=0.01, ha="left")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    save_fig(fig, out_pos)
    plt.close(fig)

    # (b) dose–response
    fig, axes = plt.subplots(len(periods), len(models), figsize=(3.1 * len(models), 3.2 * len(periods)),
                             sharey=True, squeeze=False)
    sw = up[up["variant"] == "sweep"]
    for r, P in enumerate(periods):
        for c, m in enumerate(models):
            ax = axes[r, c]
            ax.axvline(1, color=C_MUTED, lw=1, ls=":")
            for lab, col in POS_RAMP.items():
                g = sw[(sw["model"] == m) & (sw["period"] == P) & (sw["label"] == lab)]
                if not len(g):
                    continue
                s = g.groupby("mult")["echo"].agg(["mean", "sem"])
                ax.fill_between(s.index, s["mean"] - 1.96 * s["sem"], s["mean"] + 1.96 * s["sem"],
                                color=col, alpha=0.15, lw=0)
                ax.plot(s.index, s["mean"], color=col, lw=2, marker="o", ms=3, label=lab)
            ax.set_xscale("log")
            from matplotlib.ticker import NullLocator
            ax.xaxis.set_minor_locator(NullLocator())   # otherwise overlapping "3×10⁻¹" labels appear
            ax.set_xticks([0.25, 0.5, 1, 2, 3])
            ax.set_xticklabels(["0.25", "0.5", "1", "2", "3"])
            ax.set_title(TSFM_STYLE[m][0], fontsize=9, color=C_INK, loc="left")
            style(ax, r, c, "amplitude / a_in\n(1 = reaches the series' maximum)")
    fig.suptitle("Dose–response: echo vs. amplitude, relative to the range threshold "
                 "(P/2 burst, k=1, mean ± 95% CI)", fontsize=11, color=C_INK, x=0.01, ha="left")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=9, title="anomaly position",
               title_fontsize=9)
    fig.tight_layout(rect=(0, 0.07, 1, 0.95))
    save_fig(fig, out_dose)
    plt.close(fig)
    return out_pos, out_dose


def plot_dose_abs(df, out=fig_path("plausibility", "plaus_dose_abs.png"), bins=AMP_BINS, min_n=10):
    """Dose–response on the ABSOLUTE amplitude (σ), all positions on the same panel.

    Uses all upward bursts of the plausibility rows (sweep, in_range,
    out_range). Amplitudes are grouped into bins; one point = the mean
    echo in a bin (at least min_n series), with 95% CI."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    from matplotlib.ticker import NullLocator

    up = upward_rows(df, bins)
    up["bin"] = pd.cut(up["amp"], bins)
    r2 = position_r2(up, bins)
    models = [m for m in TSFM_STYLE if m in set(up["model"])]
    periods = sorted(up["period"].unique())
    fig, axes = plt.subplots(len(periods), len(models), figsize=(3.1 * len(models), 3.2 * len(periods)),
                             sharey=True, squeeze=False)
    for r, P in enumerate(periods):
        for c, m in enumerate(models):
            ax = axes[r, c]
            g = up[(up["model"] == m) & (up["period"] == P)]
            for lab, col in POS_RAMP.items():
                s = (g[g["label"] == lab].groupby("bin", observed=True)
                     .agg(x=("amp", lambda a: np.exp(np.log(a).mean())),
                          mean=("echo", "mean"), sem=("echo", "sem"), n=("echo", "size")))
                s = s[s["n"] >= min_n]
                ax.fill_between(s["x"], s["mean"] - 1.96 * s["sem"], s["mean"] + 1.96 * s["sem"],
                                color=col, alpha=0.15, lw=0)
                ax.plot(s["x"], s["mean"], color=col, lw=2, marker="o", ms=3, label=lab)
            q = r2[(r2["model"] == m) & (r2["period"] == P)].iloc[0]
            ax.text(0.97, 0.97, f"ΔR² position = {q['delta_r2']:.3f}\nR² amplitude = {q['r2_amp']:.2f}",
                    transform=ax.transAxes, ha="right", va="top", fontsize=7.5, color=C_INK)
            ax.axhline(0, color=C_MUTED, lw=0.8)
            ax.axhline(H1_THRESHOLD, color=C_INK, lw=1, ls="--")
            ax.set_xscale("log")
            ax.xaxis.set_minor_locator(NullLocator())
            ax.set_xticks([0.25, 0.5, 1, 2, 4, 8])
            ax.set_xticklabels(["0.25", "0.5", "1", "2", "4", "8"])
            ax.set_title(TSFM_STYLE[m][0], fontsize=9, color=C_INK, loc="left")
            if c == 0:
                ax.set_ylabel(f"echo, P={P}", fontsize=9)
            if r == len(periods) - 1:
                ax.set_xlabel("anomaly amplitude (σ)", fontsize=8)
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines[["left", "bottom"]].set_color(C_MUTED)
            ax.tick_params(colors=C_MUTED, labelsize=7)
            ax.grid(axis="y", color=C_GRID, lw=0.6)
            ax.set_axisbelow(True)
    fig.suptitle("Dose–response on absolute amplitude: do the position curves overlap? "
                 "(upward P/2 burst, k=1, mean ± 95% CI)", fontsize=11, color=C_INK, x=0.01, ha="left")
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=9,
               title="anomaly position", title_fontsize=9)
    fig.tight_layout(rect=(0, 0.07, 1, 0.95))
    save_fig(fig, out)
    plt.close(fig)
    return out, r2
