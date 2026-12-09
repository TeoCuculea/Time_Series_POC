"""The demo figure (python echo_poc.py demo; figures/demo/): one step, one panel per model."""

import numpy as np

from ..paths import fig_path
from .common import C_ANOM, C_CLEAN, C_INK, C_MUTED, _style, save_fig

# backends that only write files: the figure is saved, no window
FILE_BACKENDS = {"agg", "pdf", "ps", "svg", "cairo", "template"}


def plot_demo_step(panels, title, file, out_dir=None, show_periods=4):
    """One demo step: per panel the clean series, the series with the anomaly (after the remedy; the masked
    part as a gap, the anomaly faint under it), both median forecasts, the anomaly and the echo window.
    panels: [(model label, demo_step dict)], 1 or 2; file: name without .png; out_dir: None = figures/demo/;
    show_periods: context periods shown before the origin. Saved with save_fig; shown in a window (not
    blocking) unless the backend only writes files. Returns (path, figure)."""
    import os
    import matplotlib
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, len(panels), figsize=(5.6 * len(panels) + 1.2, 4.4), sharey=True, squeeze=False)
    for ax, (label, d) in zip(axes[0], panels):
        C, P, L, h = d["C"], d["period"], d["L"], len(d["fc_clean"])
        x0 = C - show_periods * P
        t, tf = np.arange(x0, C), np.arange(C, C + h)
        masked = np.isnan(d["x"])
        if masked.any():
            # the anomaly that the mask hides, faint; the gap itself is the NaN of d["x"]
            seg = np.where(masked[x0:], d["anom"][x0:], np.nan)
            ax.plot(t, seg, color=C_ANOM, lw=1.5, ls=":", alpha=0.6, label="masked (NaN)")
        ax.plot(t, d["x"][x0:], color=C_ANOM, lw=2, label="series with anomaly")
        ax.plot(t, d["clean"][x0:], color=C_CLEAN, lw=2, label="clean series")
        ax.plot(tf, d["fc_anom"], color=C_ANOM, lw=2, ls="--", label="forecast, with anomaly")
        ax.plot(tf, d["fc_clean"], color=C_CLEAN, lw=2, ls="--", label="forecast, clean")
        for s in d["starts"]:
            if s >= x0:
                ax.axvspan(s - 0.5, s + L - 0.5, color=C_ANOM, alpha=0.12, lw=0)
        ax.axvspan(C + d["lo"] - 0.5, C + d["hi"] - 0.5, facecolor="none", edgecolor=C_MUTED, hatch="///",
                   lw=0, alpha=0.5)
        ax.axvline(C - 0.5, color=C_MUTED, lw=1)
        ax.set_xlim(x0, C + h)
        ax.set_xlabel("time step", fontsize=9, color=C_MUTED)
        ax.set_title(f"{label}  |  echo = {d['echo']:.2f}", loc="left", fontsize=11, color=C_INK)
        _style(ax)
    for ax, (_, d) in zip(axes[0], panels):
        ytop = ax.get_ylim()[1]
        note = dict(textcoords="offset points", color=C_MUTED, fontsize=8)
        ax.annotate("echo window", (d["C"] + (d["lo"] + d["hi"]) / 2, ytop), xytext=(0, -2), ha="center",
                    va="top", **note)
        ax.annotate("forecast origin", (d["C"] - 0.5, ytop), xytext=(-3, -2), ha="right", va="top", rotation=90,
                    **note)
    axes[0][0].set_ylabel("value", fontsize=9, color=C_MUTED)
    fig.suptitle(title, x=0.01, ha="left", fontsize=12, color=C_INK)
    handles, labels = [], []
    for ax in axes[0]:
        for hd, lb in zip(*ax.get_legend_handles_labels()):
            if lb not in labels:
                handles.append(hd)
                labels.append(lb)
    ncol = len(labels) if len(panels) > 1 else 3          # one panel: the legend on 2 rows, inside the width
    rows = -(-len(labels) // ncol)
    fig.legend(handles, labels, loc="lower center", ncol=ncol, frameon=False, fontsize=9)
    fig.tight_layout(rect=(0, 0.065 * rows, 1, 1))
    out = os.path.join(out_dir, f"{file}.png") if out_dir else fig_path("demo", f"{file}.png")
    save_fig(fig, out)
    fig.demo_shown = matplotlib.get_backend().lower() not in FILE_BACKENDS
    if fig.demo_shown:
        plt.show(block=False)
        plt.pause(0.1)
    return out, fig


def close_demo(fig):
    """Close a demo figure (None: nothing)."""
    if fig is not None:
        import matplotlib.pyplot as plt
        plt.close(fig)
