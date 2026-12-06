"""H4: one-off vs. recurring anomaly (h4)."""

import numpy as np

from ..paths import fig_path
from .common import C_INK, C_MUTED, TSFM_STYLE, _style, save_fig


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
    save_fig(fig, out)
    plt.close(fig)
    return out
