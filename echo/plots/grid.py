"""The proportional grid: the echo by anomaly length (main2) and the interval exceedance (exceed)."""

import numpy as np

from ..grid import read_grid2
from ..metrics import mean_ci_table
from ..paths import fig_path
from .common import C_GRID, C_INK, C_MUTED, H1_THRESHOLD, TSFM_STYLE, save_fig


def plot_by_length(csv=None, k=1, metric="echo", out=None):
    """Figure for the proportional grid: the metric by anomaly length (csv: the grid2 rows, read_grid2).

    Columns = period, rows = amplitude, x axis = kind/length of the anomaly.
    metric="echo": mean ± bootstrap CI, with the baseline references.
    metric="width_in"/"width_out": width ratio -> GEOMETRIC mean ± CI,
    on a log axis (a ratio of 2 and one of 0.5 are equally far from 1)."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    from matplotlib.lines import Line2D

    is_ratio = metric in ("width_in", "width_out")      # ratios -> log axis
    is_abs = metric.startswith("width_abs")              # differences -> linear axis
    df = read_grid2(csv)
    df = df[df["k"] == k].copy()
    df["cfg"] = df["kind"] + "_" + df["len_frac"].astype(str)
    cfg_order = [("burst_0.25", "burst P/4"), ("burst_0.5", "burst P/2"),
                 ("burst_1.0", "burst P"), ("level_1.0", "level P")]
    periods, amps = sorted(df["period"].unique()), sorted(df["amp"].unique())

    # [A] Mean and CI per (model, P, amp, cfg); for ratios we work on the log scale
    tab = mean_ci_table(df, ["model", "period", "amp", "cfg", "k"], metric, geometric=is_ratio)

    names = [m for m in TSFM_STYLE if m in set(tab["model"])]
    if not (is_ratio or is_abs):
        names.append("context_parrot")
    dx = np.linspace(-0.33, 0.33, len(names))
    fig, axes = plt.subplots(len(amps), len(periods), figsize=(10, 2.9 * len(amps)),
                             sharey=True, sharex=True, squeeze=False)

    for r, amp in enumerate(amps):
        for c, P in enumerate(periods):
            ax = axes[r, c]
            sub = tab[(tab["period"] == P) & (tab["amp"] == amp)]
            # [B] References
            if is_ratio:
                ax.axhline(1, color=C_MUTED, lw=1)
                ax.set_yscale("log")
                # plain labels (1, 2, 5...) instead of 10^0, 10^1
                from matplotlib.ticker import FixedLocator, NullLocator, ScalarFormatter
                ax.yaxis.set_major_locator(FixedLocator([0.5, 1, 2, 5, 10, 20, 50]))
                ax.yaxis.set_major_formatter(ScalarFormatter())
                ax.yaxis.set_minor_locator(NullLocator())
            elif is_abs:
                ax.axhline(0, color=C_MUTED, lw=1)
                ax.axhline(1, color=C_MUTED, lw=1, ls=":")
            else:
                ax.axhline(H1_THRESHOLD, color=C_INK, lw=1.2, ls="--")
                ax.axhline(1, color=C_MUTED, lw=1, ls="-.")
                ax.axhline(0.125, color=C_MUTED, lw=1, ls=":")
                ax.axhline(0, color=C_MUTED, lw=0.8)
            # [C] Points + CI
            for i, name in enumerate(names):
                label, color, marker = TSFM_STYLE.get(name, ("context parroting", C_MUTED, "D"))
                for j, (cfg, _) in enumerate(cfg_order):
                    m = sub[(sub["model"] == name) & (sub["cfg"] == cfg)]
                    if not len(m):
                        continue
                    m = m.iloc[0]
                    ax.vlines(j + dx[i], m["ci_lo"], m["ci_hi"], color=color, lw=2)
                    ax.plot(j + dx[i], m["mean"], marker=marker, ms=7, color=color,
                            mec="white", mew=1, ls="none", label=label if j == 0 else None)
            # [D] Axes
            ax.set_xticks(range(len(cfg_order)))
            ax.set_xticklabels([lbl for _, lbl in cfg_order])
            ax.set_xlim(-0.5, len(cfg_order) - 0.5)
            ax.set_title(f"period {P}, amplitude {amp:g}σ", fontsize=10,
                         color=C_INK, loc="left")
            if c == 0:
                ax.set_ylabel(metric, fontsize=9)
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines[["left", "bottom"]].set_color(C_MUTED)
            ax.tick_params(colors=C_MUTED, labelsize=8)
            ax.grid(axis="y", color=C_GRID, lw=0.8)
            ax.set_axisbelow(True)

    # [E] Title, legend (with the reference lines), save
    what = {"echo": "Echo (forecast median)",
            "echo_q90": "Echo on the forecast's 0.9 quantile",
            "width_in": "Width of the q0.1–q0.9 interval in the echo window, relative to the clean twin",
            "width_out": "Width of the q0.1–q0.9 interval outside the window, relative to the clean twin",
            "width_abs_in": "Increase of the q0.1–q0.9 interval width in the echo window, "
                            "/ anomaly amplitude",
            "width_abs_out": "Increase of the q0.1–q0.9 interval width outside the window, "
                             "/ anomaly amplitude"}
    stat = "geometric mean" if is_ratio else "mean"
    fig.suptitle(f"{what.get(metric, metric)}, k={k} ({stat} over series, 95% bootstrap CI)",
                 fontsize=11, color=C_INK, x=0.01, ha="left")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    if is_ratio:
        handles.append(Line2D([], [], color=C_MUTED, lw=1)); labels.append("unchanged (1)")
    elif is_abs:
        handles += [Line2D([], [], color=C_MUTED, lw=1), Line2D([], [], color=C_MUTED, lw=1, ls=":")]
        labels += ["unchanged (0)", "widening = anomaly amplitude (1)"]
    else:
        handles += [Line2D([], [], color=C_INK, lw=1.2, ls="--"),
                    Line2D([], [], color=C_MUTED, lw=1, ls="-."),
                    Line2D([], [], color=C_MUTED, lw=1, ls=":")]
        labels += ["H1 threshold (0.3)", "seasonal naive (1)", "per-phase mean (0.125)"]
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0.06, 1, 0.96))
    out = out or fig_path("grid", f"bylen_{metric}_k{k}.png")
    save_fig(fig, out)
    plt.close(fig)
    return out, tab


def plot_exceed(df, out=fig_path("grid", "exceed_echo.png"), len_frac=0.5, k=1):
    """Echo vs. exceed_frac, on the P/2 burst at k=1.

    Rows = periods, columns = models; colour = amplitude (a single hue,
    light -> dark). In the corner: Spearman over all points and the mean
    of the Spearman computed separately for each amplitude."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sub = df[(df["kind"] == "burst") & (df["len_frac"] == len_frac) & (df["k"] == k)]
    models = [m for m in TSFM_STYLE if m in set(sub["model"])]
    periods, amps = sorted(sub["period"].unique()), sorted(sub["amp"].unique())
    ramp = ["#86b6ef", "#2a78d6", "#0d366b"]
    rng = np.random.default_rng(0)
    fig, axes = plt.subplots(len(periods), len(models), figsize=(3 * len(models), 3.2 * len(periods)),
                             sharex=True, sharey=True, squeeze=False)
    for r, P in enumerate(periods):
        for c, m in enumerate(models):
            ax = axes[r, c]
            g = sub[(sub["period"] == P) & (sub["model"] == m)]
            for j, amp in enumerate(amps):
                ga = g[g["amp"] == amp]
                jitter = rng.uniform(-0.012, 0.012, len(ga))   # exceed_frac is discrete
                ax.scatter(ga["exceed_frac"] + jitter, ga["echo"], s=10, color=ramp[j],
                           alpha=0.7, lw=0, label=f"{amp:g}σ")
            rho_all = g["exceed_frac"].corr(g["echo"], method="spearman")
            rho_amp = np.nanmean([ga["exceed_frac"].corr(ga["echo"], method="spearman")
                                  for _, ga in g.groupby("amp")])
            ax.text(0.98, 0.97, f"ρ all = {rho_all:.2f}\nρ per amp. = {rho_amp:.2f}",
                    transform=ax.transAxes, ha="right", va="top", fontsize=8, color=C_INK)
            ax.axhline(0, color=C_MUTED, lw=0.8)
            ax.axhline(H1_THRESHOLD, color=C_INK, lw=1, ls="--")
            ax.set_title(f"{TSFM_STYLE[m][0]}, P={P}", fontsize=9, color=C_INK, loc="left")
            if c == 0:
                ax.set_ylabel("echo", fontsize=9)
            if r == len(periods) - 1:
                ax.set_xlabel("exceed_frac", fontsize=9)
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines[["left", "bottom"]].set_color(C_MUTED)
            ax.tick_params(colors=C_MUTED, labelsize=8)
            ax.grid(color=C_GRID, lw=0.6)
            ax.set_axisbelow(True)
    fig.suptitle("Echo vs. the fraction of the anomaly lying outside the clean series' range "
                 "(P/2 burst, k=1; one point = one series)", fontsize=11, color=C_INK, x=0.01, ha="left")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, fontsize=9,
               title="amplitude", title_fontsize=9)
    fig.tight_layout(rect=(0, 0.07, 1, 0.95))
    save_fig(fig, out)
    plt.close(fig)
    return out
