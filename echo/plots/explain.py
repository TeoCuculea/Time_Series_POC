"""Explanatory figures (explain): the typical series and how the echo / the gap are measured."""

import numpy as np

from ..data import layout, make_series, make_twins, proportional_configs
from ..metrics import echo_ratio
from ..models import Forecaster
from ..paths import fig_path, res_path
from .common import C_ANOM, C_CLEAN, C_INK, C_MUTED, TSFM_STYLE, _f2, _style, save_fig


def typical_seed(csv=res_path("grid2.csv"), model="chronos_bolt_small", period=24, len_frac=0.5,
                 amp=5, k=1):
    """The series whose echo is closest to the model's mean (burst, len_frac·P, amp σ, k)."""
    import pandas as pd
    g = pd.read_csv(csv)
    g = g[(g["model"] == model) & (g["period"] == period) & (g["kind"] == "burst")
          & (g["len_frac"] == len_frac) & (g["amp"] == amp) & (g["k"] == k)]
    return int(g.loc[(g["echo"] - g["echo"].mean()).abs().idxmin(), "series"])


def typical_seed_gap(period=24, models=(("chronos_bolt_small", res_path("persist_series.csv")),
                                        ("moirai_2_small", res_path("persist_series_moirai.csv")))):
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
        mean = _mean_echo(res_path("grid2.csv"), m, P, kind="burst", len_frac=0.5, amp=amp, k=1)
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
    save_fig(fig, out)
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
            mean = None if sfx is None else _mean_echo(res_path(f"persist_series{sfx}.csv"), m, P,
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
    save_fig(fig, out)
    plt.close(fig)
    return out
