"""All figures. Colours come from the validated palette (see the dataviz skill)."""

import numpy as np

from .data import inject, layout, make_series
from .metrics import bootstrap_ci, echo_ratio, split_q
from .models import Forecaster
from .plausibility import AMP_BINS, position_r2


# Colours from the validated palette (blue / orange are distinguishable for
# colour-blind readers too); text and reference lines stay grey.
C_CLEAN, C_ANOM = "#2a78d6", "#eb6834"


C_INK, C_MUTED, C_GRID = "#0b0b0b", "#52514e", "#e4e3df"


# Position labels are stored in Romanian in results/plausibility.csv; this maps them
# to English for the figures (vale = trough, pantă = slope, vârf = peak).
POS_LABEL = {"vale": "trough", "pantă": "slope", "vârf": "peak"}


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
    out = out or f"figures/one_{name}_P{period}_{kind}L{L}_k{k}_amp{amp}_s{seed}.png"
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
    rows = []
    for (model, P, kind, amp), g in df.groupby(["model", "period", "kind", "amp"]):
        lo, hi = bootstrap_ci(g[metric].values)
        rows.append(dict(model=model, period=P, kind=kind, amp=amp, k=k,
                         mean=g[metric].mean(), ci_lo=lo, ci_hi=hi, n=len(g)))
    tab = pd.DataFrame(rows)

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
    out = out or f"figures/main_{metric}_k{k}.png"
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
    rows = []
    for (model, P, amp, cfg), g in df.groupby(["model", "period", "amp", "cfg"]):
        x = g[metric].dropna().values
        if not len(x):
            continue                       # baselines have no interval
        if is_ratio:
            lo, hi = bootstrap_ci(np.log(x))
            m, lo, hi = np.exp(np.log(x).mean()), np.exp(lo), np.exp(hi)
        else:
            (lo, hi), m = bootstrap_ci(x), x.mean()
        rows.append(dict(model=model, period=P, amp=amp, cfg=cfg, k=k,
                         metric=metric, mean=m, ci_lo=lo, ci_hi=hi, n=len(x)))
    tab = pd.DataFrame(rows)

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
    out = out or f"figures/bylen_{metric}_k{k}.png"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out, tab


def plot_persistence(curves, out="figures/persist_dh.png"):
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
    fig, axes = plt.subplots(len(models), len(periods), figsize=(11, 2.6 * len(models)),
                             sharey=True, squeeze=False)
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
                 fontsize=11, color=C_INK, x=0.01, ha="left")
    fig.text(0.01, 0.935, "Top bars = each gap's phase window. Phase copying: "
             "the curve follows the bar. Persistence: the curve stays on the left and shrinks with the gap.",
             fontsize=8, color=C_MUTED)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.92))
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def plot_plausibility(df, min_amp=0.5, out_pos="figures/plaus_positions.png",
                      out_dose="figures/plaus_dose.png"):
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
    ramp = {"vale": "#86b6ef", "pantă": "#2a78d6", "vârf": "#0d366b"}
    fig, axes = plt.subplots(len(periods), len(models), figsize=(3.1 * len(models), 3.2 * len(periods)),
                             sharey=True, squeeze=False)
    sw = up[up["variant"] == "sweep"]
    for r, P in enumerate(periods):
        for c, m in enumerate(models):
            ax = axes[r, c]
            ax.axvline(1, color=C_MUTED, lw=1, ls=":")
            for lab, col in ramp.items():
                g = sw[(sw["model"] == m) & (sw["period"] == P) & (sw["label"] == lab)]
                if not len(g):
                    continue
                s = g.groupby("mult")["echo"].agg(["mean", "sem"])
                ax.fill_between(s.index, s["mean"] - 1.96 * s["sem"], s["mean"] + 1.96 * s["sem"],
                                color=col, alpha=0.15, lw=0)
                ax.plot(s.index, s["mean"], color=col, lw=2, marker="o", ms=3, label=POS_LABEL[lab])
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


def plot_dose_abs(df, out="figures/plaus_dose_abs.png", bins=AMP_BINS, min_n=10):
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

    up = df[(df["direction"] > 0) & (df["amp"] >= bins[0]) & np.isfinite(df["echo"])].copy()
    up["bin"] = pd.cut(up["amp"], bins)
    r2 = position_r2(up, bins)
    models = [m for m in TSFM_STYLE if m in set(up["model"])]
    periods = sorted(up["period"].unique())
    ramp = {"vale": "#86b6ef", "pantă": "#2a78d6", "vârf": "#0d366b"}
    fig, axes = plt.subplots(len(periods), len(models), figsize=(3.1 * len(models), 3.2 * len(periods)),
                             sharey=True, squeeze=False)
    for r, P in enumerate(periods):
        for c, m in enumerate(models):
            ax = axes[r, c]
            g = up[(up["model"] == m) & (up["period"] == P)]
            for lab, col in ramp.items():
                s = (g[g["label"] == lab].groupby("bin", observed=True)
                     .agg(x=("amp", lambda a: np.exp(np.log(a).mean())),
                          mean=("echo", "mean"), sem=("echo", "sem"), n=("echo", "size")))
                s = s[s["n"] >= min_n]
                ax.fill_between(s["x"], s["mean"] - 1.96 * s["sem"], s["mean"] + 1.96 * s["sem"],
                                color=col, alpha=0.15, lw=0)
                ax.plot(s["x"], s["mean"], color=col, lw=2, marker="o", ms=3, label=POS_LABEL[lab])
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


def plot_exceed(df, out="figures/exceed_echo.png", len_frac=0.5, k=1):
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
