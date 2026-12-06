"""Persistence vs. phase copying (persist) and the T5 sample paths (t5-samples)."""

import numpy as np

from ..paths import fig_path
from .common import C_ANOM, C_CLEAN, C_GRID, C_INK, C_MUTED, TSFM_STYLE, _f2, _style, save_fig


def plot_persistence(curves, out=fig_path("persistence", "persist_dh.png")):
    """Mean d(h) curve for every gap: where does the effect fall in the horizon?

    Rows = models, columns = periods. Each gap has its own colour (from
    light = anomaly right before the origin, to dark = far from the origin);
    the bar of the same colour at the top shows that gap's phase window."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    cv = pd.DataFrame(curves)
    models = [m for m in TSFM_STYLE if m in set(cv["model"])]
    periods = sorted(cv["period"].unique())
    # sequential blue ramp (a single hue, light -> dark)
    ramp = ["#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]
    # header (title + subtitle) and footer (legend) in inches, so that they do not move
    # into the panels when there are few rows (1 row: Moirai / T5 alone)
    head_in, foot_in, row_in = 0.6, 0.45, 2.6
    H = row_in * len(models) + head_in + foot_in
    fig, axes = plt.subplots(len(models), len(periods), figsize=(11, H), sharey=True, squeeze=False)
    for r, m in enumerate(models):
        for c, P in enumerate(periods):
            ax = axes[r, c]
            sub = cv[(cv["model"] == m) & (cv["period"] == P)]
            gaps = sorted(sub["gap"].unique())
            ax.axhline(0, color=C_MUTED, lw=0.8)
            ax.axhline(1, color=C_MUTED, lw=1, ls=":")
            for j, gap in enumerate(gaps):
                g = sub[sub["gap"] == gap].sort_values("h")
                col = ramp[j]
                ax.fill_between(g["h"], g["d_mean"] - 1.96 * g["d_se"],
                                g["d_mean"] + 1.96 * g["d_se"], color=col, alpha=0.2, lw=0)
                ax.plot(g["h"], g["d_mean"], color=col, lw=2,
                        label=["gap 0 (right before the origin)", "gap P/8", "gap P/4", "gap P/2"][j])
                off, L = g["offset"].iloc[0], g["L"].iloc[0]
                yb = 2.05 - 0.09 * j
                ax.hlines(yb, off - 0.5, off + L - 0.5, color=col, lw=4)
            ax.set_ylim(-0.3, 2.15)
            ax.set_xlim(-0.5, P - 0.5)
            ax.set_title(f"{TSFM_STYLE[m][0]}, period {P}", fontsize=10, color=C_INK, loc="left")
            if c == 0:
                ax.set_ylabel("mean d(h)", fontsize=9)
            if r == len(models) - 1:
                ax.set_xlabel("horizon step (0 = right after the origin)", fontsize=9)
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines[["left", "bottom"]].set_color(C_MUTED)
            ax.tick_params(colors=C_MUTED, labelsize=8)
            ax.grid(axis="y", color=C_GRID, lw=0.8)
            ax.set_axisbelow(True)
    fig.suptitle("Persistence or phase copying? P/2 burst, 5σ, k=1, with varying distance "
                 "to the origin (mean over 100 series ± 95% CI)",
                 fontsize=11, color=C_INK, x=0.01, y=1 - 0.12 / H, ha="left", va="top")
    fig.text(0.01, 1 - 0.45 / H, "Top bars = each gap's phase window. Phase copying: "
             "the curve follows the bar. Persistence: the curve stays on the left and shrinks with the gap.",
             fontsize=8, color=C_MUTED, va="top")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, fontsize=9,
               bbox_to_anchor=(0.5, 0.05 / H))
    fig.tight_layout(rect=(0, foot_in / H, 1, 1 - head_in / H))
    save_fig(fig, out)
    plt.close(fig)
    return out


def plot_t5_samples(show, out=fig_path("persistence", "t5_samples.png")):
    """EXPLORATORY: the 20 sampled T5 paths of the difference (anomalous − clean twin, paired
    by sample) / injected deviation, for a few series at gap 0 and gap P/2; bold = d(h) from
    the medians (the echo metric), dashed = d(h) from the sample means; grey band = phase window.
    show: dict from echo.explore_t5.load_show (cases 'P24_gap0', 'P24_gap12')."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    cases = list(show)
    n = len(show[cases[0]]["inj"])
    head_in, foot_in, row_in = 0.6, 0.45, 1.9
    H = row_in * n + head_in + foot_in
    fig, axes = plt.subplots(n, len(cases), figsize=(11, H), sharex=True, sharey=True, squeeze=False)
    for c, case in enumerate(cases):
        v = show[case]
        P, gap = (int(x) for x in case[1:].split("_gap"))
        paths = (v["anom"] - v["clean"]) / v["inj"][:, None, None]      # (series, samples, h)
        d_med = (np.median(v["anom"], axis=1) - np.median(v["clean"], axis=1)) / v["inj"][:, None]
        d_mean = (v["anom"].mean(axis=1) - v["clean"].mean(axis=1)) / v["inj"][:, None]
        for r in range(n):
            ax = axes[r, c]
            ax.axvspan(v["lo"] - 0.5, v["hi"] - 0.5, color=C_GRID, alpha=0.7, lw=0)
            ax.axhline(0, color=C_MUTED, lw=0.8)
            ax.axhline(1, color=C_MUTED, lw=1, ls=":")
            for path in paths[r]:
                ax.plot(path, color=C_CLEAN, lw=0.6, alpha=0.35)
            ax.plot(d_med[r], color=C_ANOM, lw=2.2)
            ax.plot(d_mean[r], color=C_INK, lw=1.4, ls="--")
            e_med, e_mean = d_med[r, v["lo"]:v["hi"]].mean(), d_mean[r, v["lo"]:v["hi"]].mean()
            ax.set_title(f"series {r}, P = {P}, gap {gap}" + (" (P/2)" if gap else "") +
                         f": echo {_f2(e_med)} (median), {_f2(e_mean)} (mean)",
                         loc="left", fontsize=9, color=C_INK)
            if c == 0:
                ax.set_ylabel("d(h)", fontsize=9)
            if r == n - 1:
                ax.set_xlabel("horizon step (0 = right after the origin)", fontsize=9)
            _style(ax)
    fig.suptitle("EXPLORATORY (not pre-registered): Chronos T5, the 20 sampled paths of the "
                 "twin difference, burst P/2, 5σ, k = 1",
                 fontsize=11, color=C_INK, x=0.01, y=1 - 0.12 / H, ha="left", va="top")
    fig.text(0.01, 1 - 0.42 / H, "Paths are paired by sample (the seed is reset on every call). "
             "Grey band = phase window: steps 12–23 at gap 0, steps 0–11 at gap P/2.",
             fontsize=8, color=C_MUTED, va="top")
    h = [Line2D([], [], color=C_CLEAN, lw=1, alpha=0.6), Line2D([], [], color=C_ANOM, lw=2.2),
         Line2D([], [], color=C_INK, lw=1.4, ls="--"), Patch(facecolor=C_GRID)]
    l = ["one sampled path: (anomalous − clean) / anomaly", "d(h) from the medians (echo metric)",
         "d(h) from the sample means", "phase window"]
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.05 / H))
    fig.tight_layout(rect=(0, foot_in / H, 1, 1 - head_in / H))
    save_fig(fig, out)
    plt.close(fig)
    return out
