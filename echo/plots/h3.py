"""H3: the echo after masking / interpolation / imputation (h3)."""

import numpy as np

from ..metrics import mean_ci_table
from ..paths import fig_path
from .common import C_GRID, C_INK, C_MUTED, H1_THRESHOLD, TSFM_STYLE, _style, save_fig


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

    df: rows of results/h3/h3/ (burst P/2, all TSFMs). Columns = period, rows = amplitude; x = the
    7 TSFMs + seasonal_naive (computed here on CPU by h3_reference if df has no rows for it).
    References: 0, the H1 threshold 0.3, 1 = full copy."""
    import os
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    from matplotlib.lines import Line2D
    from ..masking import h3_reference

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
    save_fig(fig, out)
    plt.close(fig)
    return out
