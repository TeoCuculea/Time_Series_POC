"""Real-data pilot (real-a, real-b): real vs. synthetic, experiment B."""

import numpy as np

from ..models import NAN_RULE
from ..paths import fig_path
from .common import C_ANOM, C_CLEAN, C_GRID, C_INK, C_MUTED, H1_THRESHOLD, TSFM_STYLE, _f2, _style, save_fig


# Verdict A order: high group, low group (design section 7), then T5 (reported, not in the rule)
REAL_A_ORDER = ("moirai_2_small", "chronos_bolt_base", "chronos_2", "chronos_bolt_small",
                "timesfm_2p5", "tirex", "chronos_t5_small")


def plot_real_vs_synth(real_summ, synth_summ, verdicts, group, out=fig_path("real", "real_vs_synth.png")):
    """Echo on real data next to the synthetic one, at the verdict cell of A (burst P/2, 5σ, k = 1).

    real_summ: results/real/real_A_summary.csv (cluster CIs, 35 ISO weeks); synth_summ:
    results/grid/summary2_ci.csv (P = 24, CIs over 100 series); verdicts: σ method -> verdict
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
    save_fig(fig, out)
    plt.close(fig)
    return out


# Experiment B order: the 5 native-NaN models (the rule), then the 2 reported ones
REAL_B_ORDER = (*NAN_RULE, "moirai_2_small", "timesfm_2p5")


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
    save_fig(fig, out)
    plt.close(fig)
    return out
