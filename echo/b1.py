"""B1 (exploratory, branch explore-b1-false-alarm only): the cost of a false alarm on real data.

Design: docs/B1_design.md (written before the run). The 100 windows of pilot A, the clean context; the
segment the pilot's anomaly would have taken (day −1, hours 05-16) is "repaired" although it is normal.
Not part of the POC: not in the docx, not in scripts/check_doc_numbers.py."""

import numpy as np

from .metrics import group_seed, split_q
from .real import P, RESULTS, _paired_cluster_boot, real_B_layout

B1_REMEDIES = ("nan_mask", "interp", "seasonal_med3")       # the 3 remedies of the false alarm
B1_ALL = ("untreated",) + B1_REMEDIES                       # 4 calls per model; untreated = the reference
B1_BASELINES = ("seasonal_naive", "seasonal_median")        # the 2 baselines of the gate
B1_SRC = "b1_false_alarm"                                   # per-window rows: results/real/b1_false_alarm/
# measure -> (column of the rows, what it is), 4 values; the first = the main measure
B1_MEASURES = {"cost": ("mae", "MAE over the 24 h"), "cost_phase": ("mae_phase", "MAE over hours 05-16"),
               "cost_out": ("mae_out", "MAE over the other 12 h"),
               "width_change": ("width", "10-90% width over the 24 h (TSFMs only)")}
B1_GATE_TOL, B1_SAME_TOL = 1e-9, 1e-6                       # baselines vs. numpy / untreated vs. real_A


def b1_segment():
    """(start, L, lo, hi): the false alarm = context [start, start + L) (day −1, hours 05-16);
    [lo, hi) = the same hours in the forecast day."""
    L, _, starts, lo, hi = real_B_layout()
    return starts[0], L, lo, hi


def b1_windows(folder="data/real"):
    """The 100 windows of pilot A, their clean contexts (100, 192) and real forecast days (100, 24);
    checked row by row against results/real/real_windows.csv."""
    import os
    import pandas as pd
    from .real import REGIONS, candidate_windows, load_region, select_windows, window_arrays
    data = {r: load_region(r, folder) for r in REGIONS}
    win = select_windows(candidate_windows(data), seed=0)
    saved = pd.read_csv(os.path.join(RESULTS, "real_windows.csv"))
    assert saved[["region", "origin"]].equals(win[["region", "origin"]].reset_index(drop=True)), \
        "the windows differ from real_windows.csv"
    ctx, truth = window_arrays(win, data)
    return win, ctx, truth


def b1_batches(ctx):
    """remedy -> contexts (n, 192): the 4 batches (untreated + the 3 remedies on the normal segment)."""
    from .data import repair
    s, L, _, _ = b1_segment()
    return {how: np.array([repair(y, s, L, how, P) for y in ctx]) for how in B1_ALL}


def b1_rows(forecasters, windows, ctx, truth):
    """One row per model × remedy × window: mae (24 h), mae_phase (05-16), mae_out (the other 12 h),
    width (mean q0.9 − q0.1, NaN for the baselines), region / origin / weekday / week (the cluster).
    Each batch is a separate call of the same size (T5: the same sampling draws for every remedy)."""
    _, _, lo, hi = b1_segment()
    inside = np.zeros(P, bool)
    inside[lo:hi] = True
    batches = b1_batches(ctx)
    meta = windows[["region", "origin", "weekday", "week"]].to_dict("records")
    rows = []
    for name, f in forecasters.items():
        for how, x in batches.items():
            med, q1, q9 = split_q(f(x, P))
            err = np.abs(med - truth)
            width = (q9 - q1).mean(axis=1) if q1 is not None else np.full(len(x), np.nan)
            for i in range(len(x)):
                rows.append(dict(model=name, remedy=how, series=i, mae=err[i].mean(),
                                 mae_phase=err[i, inside].mean(), mae_out=err[i, ~inside].mean(),
                                 width=width[i], **meta[i]))
    return rows


def b1_expected(ctx):
    """(baseline, remedy) -> the forecast (n, 24) computed directly in numpy, for the gate:
    seasonal_naive = day −1 of the repaired context (NaN taken from day −2);
    seasonal_median = per-hour median of the 8 days of the repaired context (NaN skipped)."""
    out = {}
    for how, x in b1_batches(ctx).items():
        days = x.reshape(len(x), -1, P)
        last = days[:, -1].copy()
        gap = np.isnan(last)
        last[gap] = days[:, -2][gap]
        out["seasonal_naive", how] = last
        out["seasonal_median", how] = np.nanmedian(days, axis=1)
    return out


def b1_summary(df, n_boot=5000):
    """One row per model × remedy: the 4 measures of B1_MEASURES (mean(remedy) / mean(untreated) − 1)
    with paired cluster-bootstrap 95% CIs (ISO weeks, seed group_seed("b1", model, measure)), the mean
    MAEs, n windows, n clusters. A negative cost = the remedy improves the forecast."""
    import pandas as pd
    q = lambda b: (np.quantile(b, 0.025), np.quantile(b, 0.975))
    rows = []
    for model in dict.fromkeys(df["model"]):
        d = df[df.model == model]
        ref = d[d.remedy == "untreated"].sort_values("series")
        weeks = ref["week"].values
        for how in B1_REMEDIES:
            g = d[d.remedy == how].sort_values("series")
            if not len(g):
                continue
            assert np.array_equal(g["series"].values, ref["series"].values), f"{model} {how}: other windows"
            r = dict(model=model, remedy=how)
            for name, (col, _) in B1_MEASURES.items():
                if g[col].isna().all():
                    r[name] = r[f"{name}_lo"] = r[f"{name}_hi"] = np.nan
                    continue
                boot = _paired_cluster_boot({"a": g[col].values, "b": ref[col].values}, weeks,
                                            group_seed("b1", model, name), n_boot)
                r[name] = g[col].mean() / ref[col].mean() - 1
                r[f"{name}_lo"], r[f"{name}_hi"] = q(boot["a"] / boot["b"] - 1)
            r.update(mae_untreated=ref["mae"].mean(), mae_remedy=g["mae"].mean(), n=len(g),
                     n_clusters=len(set(weeks)), status="exploratory")
            rows.append(r)
    return pd.DataFrame(rows)


def b1_gate(df, ctx, truth, a_df=None, summ=None):
    """Gate of B1 (design section 6). Rows: kind (exact / expected), check, ok, detail.

    exact: the 2 baselines = b1_expected window by window (tolerance 1e-9 on mae, mae_phase, mae_out);
      their mae_out unchanged by every remedy; untreated mae = real_A mae_clean for every model in both
      (tolerance 1e-6).
    expected (summ given): |cost seasonal_median| < |cost seasonal_naive| per remedy; naive interp lower CI > 0."""
    import pandas as pd
    _, _, lo, hi = b1_segment()
    inside = np.zeros(P, bool)
    inside[lo:hi] = True
    out = []
    for (model, how), fc in b1_expected(ctx).items():
        g = df[(df.model == model) & (df.remedy == how)].sort_values("series")
        if not len(g):
            continue
        err = np.abs(fc - truth)
        want = {"mae": err.mean(1), "mae_phase": err[:, inside].mean(1), "mae_out": err[:, ~inside].mean(1)}
        dev = max(np.abs(g[c].values - w).max() for c, w in want.items())
        out.append(dict(kind="exact", check=f"{model} {how} = numpy", ok=bool(dev <= B1_GATE_TOL and len(g) == len(ctx)),
                        detail=f"max |dev| = {dev:.2e} over {len(g)} windows (mae, mae_phase, mae_out)"))
    for model in B1_BASELINES:
        d = df[df.model == model]
        if not len(d):
            continue
        ref = d[d.remedy == "untreated"].sort_values("series")["mae_out"].values
        dev = max(np.abs(d[d.remedy == how].sort_values("series")["mae_out"].values - ref).max() for how in B1_REMEDIES)
        out.append(dict(kind="exact", check=f"{model}: forecast outside 05-16 unchanged", ok=bool(dev == 0),
                        detail=f"max |mae_out(remedy) - mae_out(untreated)| = {dev:.2e}"))
    if a_df is not None:
        a = a_df.drop_duplicates(["model", "series"])[["model", "series", "mae_clean"]]
        j = df[df.remedy == "untreated"][["model", "series", "mae"]].merge(a, on=["model", "series"])
        for model, g in j.groupby("model", sort=False):
            dev = (g["mae"] - g["mae_clean"]).abs().max()
            n = int((df[df.remedy == "untreated"].model == model).sum())
            out.append(dict(kind="exact", check=f"untreated mae == real_A mae_clean: {model}",
                            ok=bool(dev <= B1_SAME_TOL and len(g) == n),
                            detail=f"max |dev| = {dev:.2e} over {len(g)} of {n} windows"))
    if summ is not None and set(B1_BASELINES) <= set(summ.model):
        s = summ.set_index(["model", "remedy"])
        for how in B1_REMEDIES:
            med, nai = s.loc[("seasonal_median", how), "cost"], s.loc[("seasonal_naive", how), "cost"]
            out.append(dict(kind="expected", check=f"|cost seasonal_median| < |cost seasonal_naive|, {how}",
                            ok=bool(abs(med) < abs(nai)), detail=f"median {med:.4f}, naive {nai:.4f}"))
        r = s.loc[("seasonal_naive", "interp")]
        out.append(dict(kind="expected", check="seasonal_naive interp: cost > 0 (lower CI > 0)", ok=bool(r["cost_lo"] > 0),
                        detail=f"cost {r['cost']:.4f} [{r['cost_lo']:.4f}; {r['cost_hi']:.4f}]"))
    return pd.DataFrame(out, columns=["kind", "check", "ok", "detail"])


# remedy -> (colour, marker, label): slots 1-3 of the validated palette (blue, orange, aqua) + a marker each
B1_STYLE = {"nan_mask": ("#2a78d6", "o", "nan_mask (→ NaN)"),
            "interp": ("#eb6834", "s", "interp (→ straight line)"),
            "seasonal_med3": ("#00b894", "D", "seasonal_med3 (→ median of days −2…−4)")}


def plot_b1(summ, out=None):
    """2 panels: the cost (MAE over 24 h, all models) and the change of the 10-90% width (TSFMs), per
    model × remedy, point + paired cluster-bootstrap 95% CI, line at 0. Returns the path."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import PercentFormatter
    from .models import MODELS
    from .paths import fig_path
    from .plots.common import C_GRID, C_INK, C_MUTED, TSFM_STYLE, _style, save_fig
    out = out or fig_path("real", "b1_false_alarm_cost.png")
    s = summ.set_index(["model", "remedy"])
    present = set(summ.model)
    tsfm = [m.name for m in MODELS if m.name in present]
    base = [b for b in B1_BASELINES if b in present]
    fig, axes = plt.subplots(1, 2, figsize=(10, 5.2), sharey=True)
    for ax, (measure, models, title) in zip(axes, (
            ("cost", tsfm + base, "Cost = MAE(remedy) / MAE(untreated) − 1, 24 h"),
            ("width_change", tsfm, "Width change of the 10–90% interval, 24 h"))):
        y = -np.array([i + (0.6 if i >= len(tsfm) else 0) for i in range(len(models))])
        ax.axvline(0, color=C_MUTED, lw=0.9)
        for yi, m in zip(y, models):
            for dy, how in zip((0.22, 0.0, -0.22), B1_REMEDIES):
                r = s.loc[(m, how)]
                col, mk, _ = B1_STYLE[how]
                ax.hlines(yi + dy, r[f"{measure}_lo"], r[f"{measure}_hi"], color=col, lw=1.6)
                ax.plot(r[measure], yi + dy, ls="", marker=mk, ms=5.5, color=col, mec="white", mew=0.6)
        if base and measure == "cost":
            ax.axhline(-(len(tsfm) - 0.2), color=C_GRID, lw=1)
        ax.set_yticks(-np.array([i + (0.6 if i >= len(tsfm) else 0) for i in range(len(tsfm + base))]))
        ax.set_yticklabels([TSFM_STYLE[m][0] if m in TSFM_STYLE else m for m in tsfm + base], fontsize=8.5)
        ax.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
        _style(ax)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color=C_GRID, lw=0.8)
        ax.set_title(title, fontsize=9, color=C_INK, loc="left")
    n_cl = int(summ["n_clusters"].max())
    fig.suptitle(f"B1 (exploratory): a remedy on a normal segment (day −1, 05–16), 100 real windows, "
                 f"CI over {n_cl} ISO weeks", fontsize=10, color=C_INK, x=0.01, ha="left")
    h = [Line2D([], [], color=c, marker=mk, lw=1.6, mec="white") for c, mk, _ in B1_STYLE.values()]
    fig.legend(h, [lab for _, _, lab in B1_STYLE.values()], loc="lower center", ncol=3, frameon=False, fontsize=8.5)
    fig.text(0.01, 0.075, "Negative = the remedy improves the forecast. Baselines: no interval (left panel only).",
             fontsize=7.5, color=C_MUTED)
    fig.tight_layout(rect=(0, 0.1, 1, 0.95))
    save_fig(fig, out)
    plt.close(fig)
    return out


def b1_report(n_boot=5000):
    """Summary, gate and figure from all the rows of results/real/b1_false_alarm/ (no models run).
    Writes b1_gate.csv always; b1_false_alarm_cost.csv and the figure only if every exact check passes.
    Returns (gate, summary)."""
    from .paths import read_results
    df = read_results(B1_SRC)
    _, ctx, truth = b1_windows()
    summ = b1_summary(df, n_boot)
    gate = b1_gate(df, ctx, truth, read_results("real_A"), summ)
    gate.to_csv(f"{RESULTS}/b1_gate.csv", index=False)
    for r in gate.itertuples():
        print(f"  {'ok  ' if r.ok else 'FAIL'} [{r.kind}] {r.check} | {r.detail}")
    exact = gate[gate.kind == "exact"]
    print(f"gate B1: {int(exact.ok.sum())} of {len(exact)} exact checks pass; "
          f"{int(gate[gate.kind == 'expected'].ok.sum())} of {int((gate.kind == 'expected').sum())} expectations match")
    if not exact.ok.all():
        print("an exact check fails: b1_false_alarm_cost.csv and the figure are not written")
        return gate, summ
    summ.to_csv(f"{RESULTS}/b1_false_alarm_cost.csv", index=False)
    print(f"saved: {RESULTS}/b1_gate.csv, {RESULTS}/b1_false_alarm_cost.csv,", plot_b1(summ))
    return gate, summ
