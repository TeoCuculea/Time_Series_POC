"""All figures. Colours come from the validated palette (see the dataviz skill)."""

import numpy as np

from .data import inject, layout, make_series, make_twins, proportional_configs
from .metrics import echo_ratio, mean_ci_table, split_q
from .models import Forecaster
from .plausibility import AMP_BINS, position_r2, upward_rows


# Colours from the validated palette (blue / orange are distinguishable for
# colour-blind readers too); text and reference lines stay grey.
C_CLEAN, C_ANOM = "#2a78d6", "#eb6834"


C_INK, C_MUTED, C_GRID = "#0b0b0b", "#52514e", "#e4e3df"

# Where each kind of figure is saved (the only place that maps figures to folders).
# 8 subfolders of figures/.
FIG_DIRS = {
    "grid": "figures/grid",                  # main_*, bylen_*, exceed_echo
    "persistence": "figures/persistence",    # persist_dh*
    "plausibility": "figures/plausibility",  # plaus_*
    "examples": "figures/examples",          # one_* (--plot)
    "explain": "figures/explain",            # explain_* (--explain)
    "h3": "figures/h3",
    "h4": "figures/h4",
    "real": "figures/real",                  # real_* (real-data pilot)
}


def fig_path(kind, name):
    """Path of a figure: fig_path("grid", "main_echo_k1.png") -> figures/grid/main_echo_k1.png."""
    return f"{FIG_DIRS[kind]}/{name}"


# Anomaly position in the cycle (label column of plausibility.csv): light -> dark blue
POS_RAMP = {"trough": "#86b6ef", "slope": "#2a78d6", "peak": "#0d366b"}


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
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out, r_in, r_abs, r_out


# Models shown in colour (slots 1-3 of the validated palette + different markers,
# so that identity does not depend on colour alone)
TSFM_STYLE = {
    "chronos_bolt_small": ("Chronos-Bolt small", "#2a78d6", "o"),
    "chronos_bolt_base": ("Chronos-Bolt base", "#eb6834", "s"),
    "chronos_2": ("Chronos-2", "#1baf7a", "^"),
    "timesfm_2p5": ("TimesFM 2.5", "#eda100", "v"),
    "tirex": ("TiRex", "#e87ba4", "P"),
    "chronos_t5_small": ("Chronos T5 small", "#008300", "X"),
    "moirai_2_small": ("Moirai 2.0 small", "#6250d6", "*"),
}


H1_THRESHOLD = 0.3


def plot_main(csv="results/grid.csv", k=1, metric="echo", out=None):
    """Mean echo (± 95% bootstrap CI) per model, by period × kind × amplitude.

    Rows = anomaly kind, columns = period, x axis = amplitude.
    Baselines appear as grey references, the H1 threshold as a dashed line.
    Returns (figure path, table with means and intervals)."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    # [A] Data: mean and CI per (model, period, kind, amplitude) at the chosen k
    df = pd.read_csv(csv)
    df = df[df["k"] == k]
    tab = mean_ci_table(df, ["model", "period", "kind", "amp", "k"], metric).drop(columns="metric")

    periods = sorted(tab["period"].unique())
    kinds = [kd for kd in ("burst", "spike") if kd in set(tab["kind"])]
    amps = sorted(tab["amp"].unique())
    kind_name = {"burst": "burst", "spike": "spike"}

    fig, axes = plt.subplots(len(kinds), len(periods), figsize=(10, 3.6 * len(kinds)),
                             sharey=True, squeeze=False)
    # x positions: one group per amplitude, models offset within the group
    names = list(TSFM_STYLE) + ["context_parrot"]
    dx = np.linspace(-0.27, 0.27, len(names))

    for r, kind in enumerate(kinds):
        for c, P in enumerate(periods):
            ax = axes[r, c]
            sub = tab[(tab["kind"] == kind) & (tab["period"] == P)]

            # [B] References: the H1 threshold and the per-phase mean (constant 1/8 = 0.125)
            ax.axhline(H1_THRESHOLD, color=C_INK, lw=1.2, ls="--")
            ax.axhline(0.125, color=C_MUTED, lw=1, ls=":")
            ax.axhline(0, color=C_MUTED, lw=0.8)

            # [C] Per-phase median: short grey segment in each group
            #     (depends on the amplitude, but stays close to 0)
            for j, amp in enumerate(amps):
                m = sub[(sub["model"] == "seasonal_median") & (sub["amp"] == amp)]
                if len(m):
                    ax.hlines(m["mean"].iloc[0], j - 0.4, j + 0.4, color=C_MUTED,
                              lw=1.5, label="per-phase median" if j == 0 else None)

            # [D] Points + CI: TSFMs in colour, context_parrot in grey
            for i, name in enumerate(names):
                if name in TSFM_STYLE:
                    label, color, marker = TSFM_STYLE[name]
                else:
                    label, color, marker = "context parroting", C_MUTED, "D"
                for j, amp in enumerate(amps):
                    m = sub[(sub["model"] == name) & (sub["amp"] == amp)]
                    if not len(m):
                        continue
                    m = m.iloc[0]
                    x = j + dx[i]
                    ax.vlines(x, m["ci_lo"], m["ci_hi"], color=color, lw=2)
                    ax.plot(x, m["mean"], marker=marker, ms=7, color=color,
                            mec="white", mew=1, ls="none",
                            label=label if j == 0 else None)

            # [E] Axes and titles
            ax.set_xticks(range(len(amps)))
            ax.set_xticklabels([f"{a:g}σ" for a in amps])
            ax.set_xlim(-0.5, len(amps) - 0.5)
            ax.set_title(f"{kind_name[kind]}, period {P}", fontsize=10, color=C_INK,
                         loc="left")
            if c == 0:
                ax.set_ylabel(f"{metric} (k={k})", fontsize=9)
            if r == len(kinds) - 1:
                ax.set_xlabel("anomaly amplitude", fontsize=9)
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines[["left", "bottom"]].set_color(C_MUTED)
            ax.tick_params(colors=C_MUTED, labelsize=8)
            ax.grid(axis="y", color=C_GRID, lw=0.8)
            ax.set_axisbelow(True)

    lo = min(-0.02, tab[tab["model"].isin(names)]["ci_lo"].min() - 0.01)
    axes[0, 0].set_ylim(lo, 0.36)

    # [F] Title, note about seasonal naive (=1, above the axis), legend at the bottom
    fig.suptitle(f"Anomaly echo at k={k} periods before the origin "
                 f"(mean over 30 series, 95% bootstrap CI)", fontsize=11,
                 color=C_INK, x=0.01, ha="left")
    fig.text(0.01, 0.935, "References: seasonal naive = 1 (full copy, above the axis); "
             "per-phase mean = 0.125; per-phase median ≈ 0.", fontsize=8, color=C_MUTED)
    # the reference lines go into the legend (labels inside the plot would overlap)
    from matplotlib.lines import Line2D
    handles, labels = axes[0, 0].get_legend_handles_labels()
    handles += [Line2D([], [], color=C_INK, lw=1.2, ls="--"),
                Line2D([], [], color=C_MUTED, lw=1, ls=":")]
    labels += ["H1 threshold (0.3)", "per-phase mean (0.125)"]
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0.08, 1, 0.93))
    out = out or fig_path("grid", f"main_{metric}_k{k}.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out, tab


def plot_by_length(csv="results/grid2.csv", k=1, metric="echo", out=None):
    """Figure for the proportional grid: the metric by anomaly length.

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
    df = pd.read_csv(csv)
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
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out, tab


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
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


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
    os.makedirs(os.path.dirname(out_pos) or ".", exist_ok=True)
    fig.savefig(out_pos, dpi=150)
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
    fig.savefig(out_dose, dpi=150)
    plt.close(fig)
    return out_pos, out_dose


def plot_dose_abs(df, out=fig_path("plausibility", "plaus_dose_abs.png"), bins=AMP_BINS, min_n=10):
    """Dose–response on the ABSOLUTE amplitude (σ), all positions on the same panel.

    Uses all upward bursts from plausibility.csv (sweep, in_range,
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
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out, r2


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
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


# ---------------------------------------------------------------- explanatory figures (--explain)

def typical_seed(csv="results/grid2.csv", model="chronos_bolt_small", period=24, len_frac=0.5,
                 amp=5, k=1):
    """The series whose echo is closest to the model's mean (burst, len_frac·P, amp σ, k)."""
    import pandas as pd
    g = pd.read_csv(csv)
    g = g[(g["model"] == model) & (g["period"] == period) & (g["kind"] == "burst")
          & (g["len_frac"] == len_frac) & (g["amp"] == amp) & (g["k"] == k)]
    return int(g.loc[(g["echo"] - g["echo"].mean()).abs().idxmin(), "series"])


def typical_seed_gap(period=24, models=(("chronos_bolt_small", "results/persist_series.csv"),
                                        ("moirai_2_small", "results/persist_series_moirai.csv"))):
    """The series for the gap figure: one series for all models, the one that minimizes
    the sum of |echo_phase − mean over the 100 series| over the 4 gaps and the models."""
    import pandas as pd
    parts = []
    for m, csv in models:
        p = pd.read_csv(csv)
        parts.append(p[(p["model"] == m) & (p["test"] == "distance") & (p["period"] == period)])
    p = pd.concat(parts)
    dev = (p["echo_phase"] - p.groupby(["model", "gap"])["echo_phase"].transform("mean")).abs()
    return int(dev.groupby(p["series"]).sum().idxmin())


def explain_setup(seed, period=24, amp=5, frac=0.5, n_periods_ctx=8):
    """The series and anomalies shown in the explanatory figures (k = 1).

    Returns (clean, {offset: TwinBatch of one series}, gaps): offset P/5 for the echo
    figure and P − L − gap for gap = 0, P/8, P/4, P/2 (4 values) for the gap figure."""
    C = n_periods_ctx * period
    cfg = proportional_configs(period, [("burst", frac)])[0]
    L = cfg.L
    gaps = (0, period // 8, period // 4, period // 2)
    offsets = sorted({cfg.offset, *(period - L - g for g in gaps)})
    clean = make_series(C, period, seed=seed)
    twins = {}
    for off in offsets:
        start, lo, hi = layout(C, period, 1, off, L)
        twins[off] = make_twins(clean[None], start, L, "burst", amp, lo, hi)
    return clean, twins, gaps


def explain_forecasts(forecasters: dict[str, Forecaster], seeds, period=24, amp=5, out=None):
    """Forecasts of the clean twin and of every anomalous twin, one batch per model and seed.

    Saved to `out` (.npz): keys "s<seed>__<model>__clean" and "s<seed>__<model>__off<offset>",
    each (horizon, 3) = q0.1, median, q0.9; plus period / amp, checked on load."""
    arrays = dict(period=period, amp=amp)
    for seed in seeds:
        clean, twins, _ = explain_setup(seed, period, amp)
        offs = list(twins)
        batch = np.stack([clean] + [twins[o].anom[0] for o in offs])
        for name, f in forecasters.items():
            fc = np.asarray(f(batch, period))
            arrays[f"s{seed}__{name}__clean"] = fc[0]
            for i, o in enumerate(offs):
                arrays[f"s{seed}__{name}__off{o}"] = fc[i + 1]
    if out:
        import os
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        np.savez(out, **arrays)
    return arrays


def load_explain(paths):
    """Merge several explain*.npz files (e.g. one from .venv, one from .venv-moirai)."""
    data = {}
    for p in paths:
        with np.load(p) as z:
            for key in z.files:
                if key in ("period", "amp") and key in data:
                    assert data[key] == z[key].item(), f"{p}: different {key}"
                data[key] = z[key].item() if z[key].ndim == 0 else z[key]
    return data


def _explain_view(ax, clean, tw, fc_c, fc_a, period, x0):
    """One panel: the context from x0, both twins, both forecasts (median), the
    anomaly zone, the phase window (hatched) and the forecast origin."""
    C, h = len(clean), len(fc_c)
    t_ctx, t_fc = np.arange(C), np.arange(C, C + h)
    L = tw.hi - tw.lo
    ax.axvspan(tw.start - 0.5, tw.start + L - 0.5, color=C_ANOM, alpha=0.15, lw=0)
    ax.axvspan(C + tw.lo - 0.5, C + tw.hi - 0.5, facecolor="none", edgecolor=C_MUTED,
               hatch="///", lw=0, alpha=0.5)
    ax.axvline(C - 0.5, color=C_MUTED, lw=1)
    ax.plot(t_ctx[x0:], tw.anom[0, x0:], color=C_ANOM, lw=2)
    ax.plot(t_ctx[x0:], clean[x0:], color=C_CLEAN, lw=2)
    ax.plot(t_fc, fc_a, color=C_ANOM, lw=2, ls="--")
    ax.plot(t_fc, fc_c, color=C_CLEAN, lw=2, ls="--")
    ax.set_xlim(x0, C + h)


def _f2(v):
    """Two decimals, without "-0.00"."""
    return f"{v + 0.0:.2f}" if round(v, 2) != 0 else "0.00"


def _style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(C_MUTED)
    ax.tick_params(colors=C_MUTED, labelsize=8)
    ax.grid(axis="y", color=C_GRID, lw=0.8)
    ax.set_axisbelow(True)


def _explain_legend(fig, extra=()):
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    handles = [Line2D([], [], color=C_CLEAN, lw=2), Line2D([], [], color=C_ANOM, lw=2),
               Line2D([], [], color=C_MUTED, lw=2, ls="--"),
               Patch(facecolor=C_ANOM, alpha=0.15),
               Patch(facecolor="none", edgecolor=C_MUTED, hatch="///"),
               Line2D([], [], color=C_MUTED, lw=1)]
    labels = ["clean series", "series with anomaly", "forecast (median) on each twin",
              "anomaly (k = 1)", "phase window (P steps later)", "forecast origin"]
    fig.legend(handles + [h for h, _ in extra], labels + [l for _, l in extra],
               loc="lower center", ncol=4, frameon=False, fontsize=9)


def _mean_echo(csv, model, period, **where):
    """Mean echo of the 100 series from a results CSV (None if the file / rows are missing)."""
    import os
    import pandas as pd
    if not os.path.exists(csv):
        return None
    g = pd.read_csv(csv)
    g = g[(g["model"] == model) & (g["period"] == period)]
    for c, v in where.items():
        g = g[g[c] == v]
    col = "echo" if "echo" in g else "echo_phase"
    return g[col].mean() if len(g) else None


def plot_explain_echo(data, seed, models=("chronos_bolt_small", "moirai_2_small", "tirex"),
                      out=fig_path("explain", "explain_echo.png")):
    """Figure 1: one series, one column per model; bottom: d(h) and the echo (its mean
    over the phase window), compared with the mean of the 100 series in grid2.csv."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    P, amp = data["period"], data["amp"]
    clean, twins, _ = explain_setup(seed, P, amp)
    off = proportional_configs(P, [("burst", 0.5)])[0].offset
    tw = twins[off]
    C = len(clean)
    x0 = C - 2 * P
    fig, axes = plt.subplots(2, len(models), figsize=(4.6 * len(models), 6.2), sharex=True,
                             sharey="row", gridspec_kw=dict(height_ratios=[2.3, 1]))
    for c, m in enumerate(models):
        fc_c, fc_a = data[f"s{seed}__{m}__clean"][:, 1], data[f"s{seed}__{m}__off{off}"][:, 1]
        ax, ax2 = axes[0, c], axes[1, c]
        _explain_view(ax, clean, tw, fc_c, fc_a, P, x0)
        e = echo_ratio(fc_a, fc_c, tw.lo, tw.hi, tw.inj[0])[0]
        mean = _mean_echo("results/grid2.csv", m, P, kind="burst", len_frac=0.5, amp=amp, k=1)
        title = TSFM_STYLE.get(m, (m,))[0] + f"\necho = {_f2(e)}"
        if mean is not None:
            title += f"  (mean of 100 series: {_f2(mean)})"
        ax.set_title(title, loc="left", fontsize=10, color=C_INK)
        # bottom: d(h) = (forecast with anomaly − clean forecast) / injected deviation
        d = (fc_a - fc_c) / tw.inj[0]
        ax2.axvspan(C + tw.lo - 0.5, C + tw.hi - 0.5, facecolor="none", edgecolor=C_MUTED,
                    hatch="///", lw=0, alpha=0.5)
        ax2.axvline(C - 0.5, color=C_MUTED, lw=1)
        for y in (0, 1):
            ax2.axhline(y, color=C_MUTED, lw=1, ls=":")
        ax2.plot(np.arange(C, C + P), d, color=C_INK, lw=2, marker="o", ms=3)
        ax2.hlines(e, C + tw.lo - 0.5, C + tw.hi - 0.5, color=C_ANOM, lw=2.5)
        ax2.annotate(f"echo = mean in window = {_f2(e)}", (C + (tw.lo + tw.hi) / 2 - 0.5, 1.12),
                     ha="center", va="bottom", fontsize=8, color=C_INK)
        ax2.set_xlabel("time step (context | horizon)", fontsize=9)
        if c == 0:
            ax.set_ylabel("value", fontsize=9)
            ax2.set_ylabel("d(h)", fontsize=9)
            ax2.annotate("1 = full copy", (x0, 1), xytext=(2, 2), textcoords="offset points",
                         fontsize=8, color=C_MUTED)
            ax2.annotate("0 = no trace", (x0, 0), xytext=(2, 2), textcoords="offset points",
                         fontsize=8, color=C_MUTED)
        for a_ in (ax, ax2):
            _style(a_)
    # room above the curves for the arrow: the anomaly and its phase window are one period apart
    lo_y, hi_y = axes[0, 0].get_ylim()
    axes[0, 0].set_ylim(lo_y, hi_y + 0.18 * (hi_y - lo_y))
    y_arrow = hi_y + 0.06 * (hi_y - lo_y)
    for ax in axes[0]:
        mid = 0.5 * (tw.hi - tw.lo)
        ax.annotate("", (C + tw.lo + mid - 0.5, y_arrow), (tw.start + mid - 0.5, y_arrow),
                    arrowprops=dict(arrowstyle="->", color=C_MUTED, lw=1))
        ax.annotate(f"P = {P} steps later", (C - 0.5 * P + tw.lo + mid - 0.5, y_arrow),
                    xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8,
                    color=C_MUTED)
    axes[1, 0].set_ylim(min(-0.3, axes[1, 0].get_ylim()[0]), max(1.35, axes[1, 0].get_ylim()[1]))
    fig.suptitle(f"How the echo is measured: one typical series (seed {seed}: its Bolt small "
                 f"echo is the closest to the mean of 100)\nP = {P}, "
                 f"burst P/2 at {amp:g}σ one period before the origin (k = 1)",
                 fontsize=11, color=C_INK, x=0.01, ha="left")
    _explain_legend(fig, [((plt.Line2D([], [], color=C_INK, lw=2, marker="o", ms=3)),
                           "d(h) = Δ forecast / injected deviation")])
    fig.tight_layout(rect=(0, 0.07, 1, 0.93))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def plot_explain_gap(data, seed, models=("chronos_bolt_small", "moirai_2_small"),
                     out=fig_path("explain", "explain_gap.png")):
    """Figure 2: the same series, the burst moved so that gap = 0, P/8, P/4, P/2 steps
    remain between its end and the forecast origin; rows = gaps, columns = models.
    Phase copying: the effect stays in the hatched window, which moves with the gap.
    Persistence: the effect sits at the start of the horizon and shrinks with the gap."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    P, amp = data["period"], data["amp"]
    clean, twins, gaps = explain_setup(seed, P, amp)
    C = len(clean)
    L = P // 2
    x0 = C - 2 * P
    names = {0: "", P // 8: " (P/8)", P // 4: " (P/4)", P // 2: " (P/2)"}
    fig, axes = plt.subplots(len(gaps), len(models), figsize=(6.2 * len(models), 2.9 * len(gaps)),
                             sharex=True, sharey=True, squeeze=False)
    for r, gap in enumerate(gaps):
        off = P - L - gap
        tw = twins[off]
        for c, m in enumerate(models):
            ax = axes[r, c]
            fc_c, fc_a = data[f"s{seed}__{m}__clean"][:, 1], data[f"s{seed}__{m}__off{off}"][:, 1]
            _explain_view(ax, clean, tw, fc_c, fc_a, P, x0)
            d = (fc_a - fc_c) / tw.inj[0]
            e_phase, e_start = d[off:off + L].mean(), d[:L].mean()
            sfx = "" if m == "chronos_bolt_small" else "_moirai" if m == "moirai_2_small" else None
            mean = None if sfx is None else _mean_echo(f"results/persist_series{sfx}.csv", m, P,
                                                       test="distance", gap=gap)
            title = (f"{TSFM_STYLE.get(m, (m,))[0]}, gap = {gap}{names[gap]}\n"
                     f"echo in the phase window {_f2(e_phase)}")
            if mean is not None:
                title += f" (mean of 100 series: {_f2(mean)})"
            title += f";  in the first {L} steps {_f2(e_start)}"
            ax.set_title(title, loc="left", fontsize=9, color=C_INK)
            # bracket for the gap between the anomaly's end and the origin
            ybot = ax.get_ylim()[0]
            if gap:
                ax.annotate("", (C - 0.5, ybot), (tw.start + L - 0.5, ybot),
                            arrowprops=dict(arrowstyle="<->", color=C_INK, lw=1))
            ax.annotate(f"gap {gap}", (C - 0.5 - gap / 2, ybot), xytext=(0, 3),
                        textcoords="offset points", ha="center", fontsize=8, color=C_INK)
            if c == 0:
                ax.set_ylabel("value", fontsize=9)
            if r == len(gaps) - 1:
                ax.set_xlabel("time step (context | horizon)", fontsize=9)
            _style(ax)
    fig.suptitle(f"Phase copying or persistence? The same series (seed {seed}, P = {P}), "
                 f"burst P/2 at {amp:g}σ, moved closer to the forecast origin",
                 fontsize=11, color=C_INK, x=0.01, ha="left")
    fig.text(0.01, 0.951, f"Series {seed} was chosen by a rule fixed in advance: the one series (same for "
             "both models) that minimizes the sum of |echo − mean of 100 series| over the 4 gaps "
             "and the 2 models.", fontsize=8.5, color=C_MUTED)
    _explain_legend(fig)
    fig.tight_layout(rect=(0, 0.05, 1, 0.945))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out

# ---------------------------------------------------------------- H4 (--h4)

def plot_h4(summ, out=fig_path("h4", "h4_echo_m.png")):
    """Echo vs. m (occurrences in the last m periods), one line per TSFM, mean ± 95% CI.

    Rows = period, columns = remedy (untreated, nan_mask, seasonal_med3). References:
    1 = full copy (the ideal for a recurrent pattern, m = 8), the per-phase mean (m/8)."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    remedies = ["untreated", "nan_mask", "seasonal_med3"]
    periods = sorted(summ["period"].unique())
    models = [m for m in TSFM_STYLE if m in set(summ["model"])]
    ms = (1, 2, 4, 8)
    dx = np.linspace(-0.12, 0.12, len(models))
    fig, axes = plt.subplots(len(periods), len(remedies), figsize=(4.4 * len(remedies), 3.6 * len(periods)),
                             sharey=True, squeeze=False)
    for r, P in enumerate(periods):
        for c, how in enumerate(remedies):
            ax = axes[r, c]
            ax.axhline(1, color=C_MUTED, lw=1, ls="-.")
            ax.axhline(0, color=C_MUTED, lw=0.8)
            ref = summ[(summ.model == "seasonal_mean") & (summ.period == P) & (summ.remedy == how)]
            if len(ref):
                ax.plot(np.log2(ms), [ref.iloc[0][f"E{m}"] for m in ms], color=C_MUTED, lw=1, ls=":")
            for i, m_ in enumerate(models):
                s = summ[(summ.model == m_) & (summ.period == P) & (summ.remedy == how)]
                if not len(s):
                    continue
                s = s.iloc[0]
                label, color, marker = TSFM_STYLE[m_]
                x = np.log2(ms) + dx[i]
                y = [s[f"E{m}"] for m in ms]
                ax.vlines(x, [s[f"E{m}_lo"] for m in ms], [s[f"E{m}_hi"] for m in ms], color=color, lw=1.5)
                ax.plot(x, y, color=color, lw=1.5, marker=marker, ms=6, mec="white", mew=0.8,
                        label=label)
            ax.set_xticks(np.log2(ms))
            ax.set_xticklabels([str(m) for m in ms])
            ax.set_title(f"{how}, P = {P}", loc="left", fontsize=10, color=C_INK)
            if c == 0:
                ax.set_ylabel("echo (one occurrence = 1)", fontsize=9)
            if r == len(periods) - 1:
                ax.set_xlabel("m = periods with the anomaly (1 = one-off, 8 = every period)", fontsize=8)
            _style(ax)
    fig.suptitle("H4: echo of a burst P/2 (5σ) repeated in the last m periods; the remedy touches "
                 "only the most recent occurrence (mean of 100 series ± 95% CI)",
                 fontsize=11, color=C_INK, x=0.01, ha="left")
    h, l = axes[0, 0].get_legend_handles_labels()
    h += [Line2D([], [], color=C_MUTED, lw=1, ls="-."), Line2D([], [], color=C_MUTED, lw=1, ls=":")]
    l += ["full copy (1)", "per-phase mean (baseline)"]
    fig.legend(h, l, loc="lower center", ncol=5, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0.08, 1, 0.95))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out

# The 5 H3 repairs in the H3 figure: label, colour, marker (nan_mask_center50 = lighter nan_mask)
H3_STYLE = {
    "untreated": ("untreated (anomaly left in place)", C_INK, "o"),
    "nan_mask": ("nan_mask (NaN on the anomaly)", "#2a78d6", "s"),
    "nan_mask_center50": ("nan_mask_center50 (NaN on its central half)", "#86b6ef", "s"),
    "interp": ("interp (linear interpolation)", "#eb6834", "^"),
    "seasonal": ("seasonal (previous period, y[t−P])", "#1baf7a", "D"),
}
# Models whose nan_mask is not native NaN (2): the NaN is filled inside the model
H3_NOT_NATIVE = {"timesfm_2p5": "linear interpolation", "moirai_2_small": "causal mean"}


def plot_h3(df, k=1, out=fig_path("h3", "h3_echo_remedy.png")):
    """Echo after each H3 repair, per model: mean ± 95% CI (bootstrap of mean_ci_table).

    df: rows of h3*.csv (burst P/2, all TSFMs). Columns = period, rows = amplitude; x = the
    7 TSFMs + seasonal_naive (computed here on CPU by h3_reference if df has no rows for it).
    References: 0, the H1 threshold 0.3, 1 = full copy."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    from matplotlib.lines import Line2D
    from .masking import h3_reference

    df = df[df["k"] == k]
    periods, amps = sorted(df["period"].unique()), sorted(df["amp"].unique())
    if "seasonal_naive" not in set(df["model"]):
        df = pd.concat([df, pd.DataFrame(h3_reference(periods, amps, ks=(k,)))], ignore_index=True)
    tab = mean_ci_table(df, ["model", "period", "amp", "variant"], "echo").set_index(
        ["model", "period", "amp", "variant"])
    models = [m for m in TSFM_STYLE if m in set(df["model"])] + ["seasonal_naive"]
    names = {**{m: s[0] for m, s in TSFM_STYLE.items()}, "seasonal_naive": "seasonal naive"}
    xlabels = [names[m].replace(" ", "\n", 1) + (" †" if m in H3_NOT_NATIVE else "") for m in models]
    dx = np.linspace(-0.3, 0.3, len(H3_STYLE))

    fig, axes = plt.subplots(len(amps), len(periods), figsize=(7.2 * len(periods), 3.3 * len(amps)),
                             sharex=True, sharey=True, squeeze=False)
    for r, amp in enumerate(amps):
        for c, P in enumerate(periods):
            ax = axes[r, c]
            ax.axhline(0, color=C_MUTED, lw=0.8)
            ax.axhline(H1_THRESHOLD, color=C_MUTED, lw=1, ls="--")
            ax.axhline(1, color=C_MUTED, lw=1, ls="-.")
            ax.axvline(len(models) - 1.5, color=C_GRID, lw=1)      # TSFMs | reference
            for j, (how, (label, color, marker)) in enumerate(H3_STYLE.items()):
                for i, m in enumerate(models):
                    if (m, P, amp, how) not in tab.index:
                        continue                                   # e.g. NaN into seasonal_naive
                    s = tab.loc[(m, P, amp, how)]
                    ax.vlines(i + dx[j], s["ci_lo"], s["ci_hi"], color=color, lw=1.4)
                    ax.plot(i + dx[j], s["mean"], ls="", marker=marker, ms=5.5, color=color,
                            mec="white", mew=0.6)
            ax.set_title(f"P = {P}, amplitude {amp}σ", loc="left", fontsize=10, color=C_INK)
            if c == 0:
                ax.set_ylabel("echo", fontsize=9)
            _style(ax)
    for ax in axes[-1]:
        ax.set_xticks(range(len(models)))
        ax.set_xticklabels(xlabels, fontsize=8)
    fig.suptitle(f"H3: echo of a burst P/2 (k = {k}) after each repair, mean of 100 series ± 95% CI",
                 fontsize=11, color=C_INK, x=0.01, ha="left")
    h = [Line2D([], [], ls="", marker=mk, color=col, ms=6) for _, col, mk in H3_STYLE.values()]
    h += [Line2D([], [], color=C_MUTED, lw=1, ls="--"), Line2D([], [], color=C_MUTED, lw=1, ls="-.")]
    l = [s[0] for s in H3_STYLE.values()] + [f"H1 threshold ({H1_THRESHOLD})", "full copy (1)"]
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.025))
    note = ("† nan_mask is not native NaN here: " +
            ", ".join(f"{names[m]} fills the NaN by {how}" for m, how in H3_NOT_NATIVE.items()) +
            ". seasonal naive (reference, CPU) takes no NaN: no nan_mask markers.")
    fig.text(0.01, 0.005, note, fontsize=8, color=C_MUTED, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.08, 1, 0.96))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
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
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


# Verdict A order: high group, low group (design section 7), then T5 (reported, not in the rule)
REAL_A_ORDER = ("moirai_2_small", "chronos_bolt_base", "chronos_2", "chronos_bolt_small",
                "timesfm_2p5", "tirex", "chronos_t5_small")


def plot_real_vs_synth(real_summ, synth_summ, verdicts, group, out=fig_path("real", "real_vs_synth.png")):
    """Echo on real data next to the synthetic one, at the verdict cell of A (burst P/2, 5σ, k = 1).

    real_summ: results/real/real_A_summary.csv (cluster CIs, 35 ISO weeks); synth_summ:
    results/summary2_ci.csv (P = 24, CIs over 100 series); verdicts: σ method -> verdict
    table (real_A_verdict*.csv); group: real_A_group.csv (D per σ method). 2 panels: σ = std
    (the pre-registered verdict), σ = mad (robustness, same rule, reported only)."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    rs = real_summ[(real_summ["metric"] == "echo") & (real_summ["len_frac"] == 0.5)
                   & (real_summ["amp"] == 5) & (real_summ["k"] == 1)].set_index(["sd_method", "model"])
    ss = synth_summ[(synth_summ["metric"] == "echo") & (synth_summ["cfg"] == "burst_0.5") & (synth_summ["amp"] == 5)
                    & (synth_summ["k"] == 1) & (synth_summ["period"] == 24)].set_index("model")
    models = [m for m in REAL_A_ORDER if m in set(rs.index.get_level_values("model"))]
    # y position: one row per model, a half-row gap between the groups
    y = -np.array([i + (0.5 if i >= 4 else 0) + (0.5 if i >= 6 else 0) for i in range(len(models))])
    C_SYN, C_REAL = C_MUTED, C_CLEAN
    fig, axes = plt.subplots(1, 2, figsize=(10, 5.0), sharey=True, sharex=True)
    titles = {"std": "σ = std of the context (pre-registered verdict)",
              "mad": "σ = MAD (robustness: same rule, not in the verdict)"}
    for ax, sd in zip(axes, ("std", "mad")):
        ax.axvline(0, color=C_MUTED, lw=0.8)
        ax.axvline(H1_THRESHOLD, color=C_MUTED, lw=1, ls="--")
        for yi, m in zip(y, models):
            for dy, src, col, mk, mfc in ((0.15, ss.loc[m], C_SYN, "o", "white"),
                                          (-0.15, rs.loc[(sd, m)], C_REAL, "o", C_REAL)):
                ax.hlines(yi + dy, src["ci_lo"], src["ci_hi"], color=col, lw=1.6)
                ax.plot(src["mean"], yi + dy, ls="", marker=mk, ms=6.5, color=col, mfc=mfc, mew=1.4)
        v, g = verdicts.get(sd), group.set_index("sd_method").loc[sd] if sd in set(group["sd_method"]) else None
        if v is not None and g is not None:
            txt = (f"{int(v['replicates'].sum())} of {len(v)} replicate, {int(v['contradicts'].sum())} contradict"
                   + (f":\n{', '.join(TSFM_STYLE[m][0] for m in v.loc[v['contradicts'], 'model'])}"
                      if v['contradicts'].any() else "")
                   + f"\nD (high − low group) = {_f2(g['D'])} [{_f2(g['ci_lo'])}; {_f2(g['ci_hi'])}]")
            # in the free band above the first row (ylim raised below)
            ax.text(0.01, 0.985, txt, transform=ax.transAxes, ha="left", va="top", fontsize=8, color=C_INK,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
        ax.set_title(titles[sd], loc="left", fontsize=9.5, color=C_INK)
        ax.set_xlabel("echo (burst P/2, 5σ, k = 1)", fontsize=9)
        ax.set_ylim(y.min() - 0.6, 1.9)
        _style(ax)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color=C_GRID, lw=0.8)
    for yb in (y[3] - 0.75, y[5] - 0.75):
        for ax in axes:
            ax.axhline(yb, color=C_GRID, lw=1)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([TSFM_STYLE[m][0] + ("\n(not in the rule)" if m == "chronos_t5_small" else "")
                             for m in models], fontsize=8.5)
    n_cl = int(rs["n_clusters"].max())
    fig.suptitle(f"Real-data pilot, experiment A: synthetic (P = 24) vs. real SMARD load "
                 f"(100 windows, CI over {n_cl} ISO-week clusters)", fontsize=10.5, color=C_INK, x=0.01, ha="left")
    h = [Line2D([], [], color=C_SYN, marker="o", mfc="white", mew=1.4, lw=1.6),
         Line2D([], [], color=C_REAL, marker="o", lw=1.6),
         Line2D([], [], color=C_MUTED, lw=1, ls="--")]
    l = ["synthetic, P = 24 (mean, 95% CI over 100 series)", "real (mean, 95% cluster-bootstrap CI)",
         f"threshold {H1_THRESHOLD}"]
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=8.5)
    fig.text(0.01, 0.075, "Groups (top to bottom): high group, low group (verdict A), Chronos T5 (reported only). "
             "The synthetic points are the same in both panels.", fontsize=7.5, color=C_MUTED)
    fig.tight_layout(rect=(0, 0.1, 1, 0.95))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


# Experiment B order: the 5 native-NaN models (the rule), then the 2 reported ones
REAL_B_ORDER = ("chronos_bolt_small", "chronos_bolt_base", "chronos_2", "tirex", "chronos_t5_small",
                "moirai_2_small", "timesfm_2p5")


def plot_real_B(summ, verdict_text=None, out=fig_path("real", "real_B.png")):
    """Experiment B: the K ratio E8(remedy) / E8(untreated) per model, nan_mask next to interp,
    with the paired cluster-bootstrap 95% CI, the K line 0.8, 0 and 1 (full pattern kept).

    summ: results/real/real_B_summary.csv; verdict_text: printed in the corner (optional)."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    s = summ.set_index(["model", "remedy"])
    models = [m for m in REAL_B_ORDER if (m, "nan_mask") in s.index]
    # y position: one row per model, a half-row gap before the reported models
    y = -np.array([i + (0.6 if i >= 5 else 0) for i in range(len(models))])
    style = {"nan_mask": (C_CLEAN, "o", "nan_mask (day −1 → NaN)"),
             "interp": (C_ANOM, "s", "interp (day −1 → straight line)")}
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    ax.axvline(0, color=C_MUTED, lw=0.8)
    ax.axvline(1, color=C_MUTED, lw=1, ls="-.")
    ax.axvline(0.8, color=C_MUTED, lw=1, ls="--")
    for yi, m in zip(y, models):
        for dy, how in ((0.14, "nan_mask"), (-0.14, "interp")):
            r = s.loc[(m, how)]
            col, mk, _ = style[how]
            ax.hlines(yi + dy, r["ratio8_lo"], r["ratio8_hi"], color=col, lw=1.6)
            ax.plot(r["ratio8"], yi + dy, ls="", marker=mk, ms=6.5, color=col, mec="white", mew=0.6)
    ax.axhline(y[4] - 0.8, color=C_GRID, lw=1)
    ax.set_yticks(y)
    ax.set_yticklabels([TSFM_STYLE[m][0] + ("\n(reported)" if m not in REAL_B_ORDER[:5] else "") for m in models],
                       fontsize=8.5)
    ax.set_xlabel("K ratio = E8(remedy) / E8(untreated)   (1 = the recurring pattern is kept)", fontsize=9)
    _style(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=C_GRID, lw=0.8)
    ax.set_ylim(y.min() - 0.6, 1.3)
    if verdict_text:
        ax.text(0.01, 0.985, verdict_text, transform=ax.transAxes, ha="left", va="top", fontsize=8, color=C_INK,
                bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
    n_cl = int(s["n_clusters"].max())
    fig.suptitle(f"Real-data pilot, experiment B: is the recurring burst kept? "
                 f"(100 windows, CI over {n_cl} ISO weeks)", fontsize=10, color=C_INK, x=0.01, ha="left")
    h = [Line2D([], [], color=c, marker=mk, lw=1.6, mec="white") for c, mk, _ in style.values()]
    h += [Line2D([], [], color=C_MUTED, lw=1, ls="--")]
    l = [lab for _, _, lab in style.values()] + ["K line 0.8"]
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=8.5)
    fig.text(0.01, 0.07, "Top: the 5 native-NaN models (verdict B). Bottom: reported only. Moirai: uni2ts fills "
             "NaN with the causal mean\nand passes the observed mask; TimesFM: the NaN are linearly interpolated "
             "inside timesfm, so nan_mask = interp.", fontsize=7.3, color=C_MUTED)
    fig.tight_layout(rect=(0, 0.12, 1, 0.95))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out
