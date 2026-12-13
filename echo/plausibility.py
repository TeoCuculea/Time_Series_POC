"""Plausibility hypothesis: anomaly within / beyond the series' range (--plaus)."""

import numpy as np

from .data import layout, make_series, make_twins, proportional_configs
from .metrics import echo_ratio, exceedance, group_seed, split_q, width_change
from .models import Forecaster


def level_label(level):
    """Position label of a level of the clean shape (0 = trough .. 1 = peak), 3 values: trough (< 1/3),
    slope, peak (> 2/3)."""
    return "trough" if level < 1 / 3 else ("peak" if level > 2 / 3 else "slope")


def position_shift(period, seed, center, j, n_pos=8):
    """The shift that puts the anomaly's center at point j (out of n_pos) of the cycle.

    Point 0 = the trough of the noise-free shape of series `seed`; the following
    points are P/n_pos steps apart after the trough. Returns (shift, level, label):
    level = value of the shape at that point, scaled 0 (trough) .. 1 (peak);
    label, 3 values: trough (level < 1/3), slope, peak (level > 2/3)."""
    shape = make_series(period, period, noise=0.0, seed=seed)   # one period, no noise
    v0 = int(np.argmin(shape))
    p = (v0 + j * period // n_pos) % period
    shift = (p - center) % period
    level = (shape[p] - shape.min()) / (shape.max() - shape.min())
    return shift, level, level_label(level)


def amp_to_reach(clean, start, L, target, direction=+1):
    """The amplitude (in σ) at which the burst reaches EXACTLY the level `target`.

    The burst adds amp·σ·w[t] (w = Hann bell). Point t reaches the target when
    amp = (target − clean[t]) / (σ·w[t]); the first point to reach it gives the
    minimum. direction=−1: same logic for a downward burst (drop)."""
    w = np.hanning(L + 2)[1:-1]
    sd = clean.std()
    seg = clean[start:start + L]
    return np.min(direction * (target - seg) / (sd * w))


SWEEP_MULTS = (0.25, 0.5, 0.75, 0.95, 1.25, 1.5, 2.0, 3.0)


def plausibility_test(forecasters: dict[str, Forecaster], periods=(24, 48), n_pos=8, n_series=100,
                      mults=SWEEP_MULTS, out_margin=2.0, drop_fixed=5.0, frac=0.5,
                      n_periods_ctx=8):
    """Step B: the same P/2 burst (offset P/5, k=1), moved to 8 points of the cycle.

    At every point and series, variants (amplitudes computed per series):
      sweep × m   : m · a_in, where a_in = the amplitude that reaches the context maximum
      in_range    : a_in (reaches the maximum, does not exceed it)
      out_range   : exceeds the maximum by out_margin·σ
      drop_in     : downward burst that reaches the context minimum
      drop_out    : downward burst below the minimum by out_margin·σ
      drop_fixed  : downward burst of drop_fixed·σ ("power outage")
    All variants of one point go through a single model call (one big batch), except for a sampling model
    (f.sampling, Chronos T5): the clean batch and each variant's batch go in separate calls of n_series, so
    each twin pair gets the same random draws (the seed is reset on every call; docs/PLAUS_design.md, note 5)."""
    rows = []
    for P in periods:
        cfg = proportional_configs(P, [("burst", frac)])[0]
        L, off = cfg.L, cfg.offset
        C = n_periods_ctx * P
        start, lo, hi = layout(C, P, 1, off, L)
        center = start + L // 2
        for j in range(n_pos):
            info, cleans = [], []
            for s in range(n_series):
                sh, level, label = position_shift(P, s, center, j, n_pos)
                y = make_series(C, P, seed=s, shift=sh)
                sd = y.std()
                info.append(dict(series=s, level=level, label=label, sd=sd,
                                 a_in=amp_to_reach(y, start, L, y.max(), +1),
                                 a_out=amp_to_reach(y, start, L, y.max() + out_margin * sd, +1),
                                 d_in=amp_to_reach(y, start, L, y.min(), -1),
                                 d_out=amp_to_reach(y, start, L, y.min() - out_margin * sd, -1)))
                cleans.append(y)
            cleans = np.array(cleans)
            # list of variants: (name, multiplier, direction, per-series amplitude)
            variants = [("sweep", m, +1, [m * x["a_in"] for x in info]) for m in mults]
            # 0.999: without it, rounding puts the anomaly's peak ~1e-16 above the maximum
            variants += [("in_range", 1.0, +1, [0.999 * x["a_in"] for x in info]),
                         ("out_range", np.nan, +1, [x["a_out"] for x in info]),
                         ("drop_in", 1.0, -1, [0.999 * x["d_in"] for x in info]),
                         ("drop_out", np.nan, -1, [x["d_out"] for x in info]),
                         ("drop_fixed", np.nan, -1, [drop_fixed] * n_series)]
            # one batch of twins per variant (per-series amplitudes, signed)
            twins = [make_twins(cleans, start, L, "burst", [sign * a for a in amps], lo, hi)
                     for _, _, sign, amps in variants]
            big = np.concatenate([cleans] + [tw.anom for tw in twins])
            for name, f in forecasters.items():
                if getattr(f, "sampling", False):
                    parts = [split_q(f(b, P)) for b in [cleans] + [tw.anom for tw in twins]]
                    med, q10, q90 = (np.concatenate([q[k] for q in parts]) for k in range(3))
                else:
                    med, q10, q90 = split_q(f(big, P))
                for v, (vname, mult, sign, amps) in enumerate(variants):
                    b = (v + 1) * n_series            # the variant's block in the big batch
                    for i in range(n_series):
                        anom, inj = twins[v].anom[i], twins[v].inj[i]
                        with np.errstate(divide="ignore", invalid="ignore"):
                            e, e_abs, ctrl = echo_ratio(med[b + i], med[i], lo, hi, inj)
                            tail_a, tail_c = (q90, q90) if sign > 0 else (q10, q10)
                            e_tail = echo_ratio(tail_a[b + i], tail_c[i], lo, hi, inj)[0]
                            w_abs = width_change(q10[b + i], q90[b + i], q10[i], q90[i],
                                                 lo, hi, inj)[2]
                        ef, em = exceedance(cleans[i], anom, start, L)
                        x = info[i]
                        rows.append(dict(model=name, period=P, pos=j, level=x["level"],
                                         label=x["label"], variant=vname, mult=mult,
                                         direction=sign, amp=sign * amps[i],
                                         a_in=x["a_in"], d_in=x["d_in"], series=i,
                                         echo=e, echo_abs=e_abs, echo_tail=e_tail,
                                         width_abs_in=w_abs, control=ctrl,
                                         exceed_frac=ef, exceed_max=em,
                                         shift_sigma=e * abs(inj) / x["sd"]))
    return rows


# The 5 models of the pre-registered decision rule and of the sentences of section 5.6, listed explicitly.
# Models added later (e.g. Chronos T5 and Moirai, step 4) get summary rows of their own (each group of rows
# has its own bootstrap seed) and change nothing for these 5 (tests/test_plausibility_models.py).
RULE_MODELS = ("chronos_bolt_small", "chronos_bolt_base", "chronos_2", "timesfm_2p5", "tirex")


def rule_rows(tab):
    """The rows of a plausibility table (summary, position_r2) for the 5 models of the rule."""
    return tab[tab["model"].isin(RULE_MODELS)]


RULE_PERIODS = (24, 48)
RULE_LABELS = ("trough", "slope")                         # 2 positions of the rule: trough, slope
RULE_NEW = ("chronos_2", "timesfm_2p5", "tirex")          # extension clause: the newer models


def plausibility_rule(summ):
    """The pre-registered decision rule (docs/PLAUS_design.md) on the summary contrasts, for RULE_MODELS.

    summ: plausibility_summary(...)[0]. Per cell (model × P × trough / slope):
      cond1     : in_out_echo, lower CI bound > 0
      cond2_*   : in_out_shift; _mean: mean ≥ 0, _ci: lower CI bound > 0
      cond3_*   : kink; _mean: mean > 0, _ci: lower CI bound > 0
      met_*     : cond1 and cond2_* and cond3_*   (2 readings: mean, ci)
    Model rows: met_* = met in all its 4 cells (P = 24, 48 × trough, slope); cond* = held in all 4.
    Extension row: met_* = the rule met for at least one of RULE_NEW. A missing contrast = not met.
    Other models of summ (e.g. Chronos T5, Moirai; docs/PLAUS_design.md, note 5): the same cells and model
    rows, after the extension row, level = reported_cell / reported_model (not in the verdict).
    Returns one table, level, 5 values: cell / model / extension / reported_cell / reported_model; the
    RULE_MODELS rows first, in their order, then the other models in the order of the registry."""
    import pandas as pd
    s = summ.set_index(["model", "period", "label", "contrast"])

    def get(m, P, lab, contrast, col):
        key = (m, P, lab, contrast)
        return float(s.loc[key, col]) if key in s.index else np.nan

    def cell(m, P, lab, level):
        r = dict(level=level, model=m, period=P, label=lab,
                 echo_ci_lo=get(m, P, lab, "in_out_echo", "ci_lo"),
                 shift_mean=get(m, P, lab, "in_out_shift", "mean"),
                 shift_ci_lo=get(m, P, lab, "in_out_shift", "ci_lo"),
                 kink_mean=get(m, P, lab, "kink", "mean"),
                 kink_ci_lo=get(m, P, lab, "kink", "ci_lo"))
        r.update(cond1=r["echo_ci_lo"] > 0, cond2_mean=r["shift_mean"] >= 0, cond2_ci=r["shift_ci_lo"] > 0,
                 cond3_mean=r["kink_mean"] > 0, cond3_ci=r["kink_ci_lo"] > 0)
        for rd in ("mean", "ci"):
            r[f"met_{rd}"] = r["cond1"] and r[f"cond2_{rd}"] and r[f"cond3_{rd}"]
        return r

    def cell_rows(names, level):
        rows = []
        for m in names:
            for P in RULE_PERIODS:
                for lab in RULE_LABELS:
                    rows.append(cell(m, P, lab, level))
        return pd.DataFrame(rows)

    flags = ["cond1", "cond2_mean", "cond2_ci", "cond3_mean", "cond3_ci", "met_mean", "met_ci"]

    def model_rows(cells, level):
        return cells.groupby("model", sort=False)[flags].all().reset_index().assign(level=level)

    cells = cell_rows(RULE_MODELS, "cell")
    models = model_rows(cells, "model")
    ext = dict(level="extension", model=" / ".join(RULE_NEW))
    for rd in ("mean", "ci"):
        ext[f"met_{rd}"] = bool(models.loc[models["model"].isin(RULE_NEW), f"met_{rd}"].any())
    parts = [cells, models, pd.DataFrame([ext])]
    from .models import MODELS
    order = [m.name for m in MODELS]
    other = sorted(set(summ["model"]) - set(RULE_MODELS), key=lambda m: (order.index(m) if m in order else len(order), m))
    if other:
        rep = cell_rows(other, "reported_cell")
        parts += [rep, model_rows(rep, "reported_model")]
    out = pd.concat(parts, ignore_index=True)
    return out[["level", "model", "period", "label", "echo_ci_lo", "shift_mean", "shift_ci_lo", "kink_mean",
                "kink_ci_lo"] + flags].astype({"period": "Int64"})


def plausibility_summary(df, min_amp=0.5, n_boot=2000):
    """The contrasts from the decision rule, per (model, P, position label).

    Excludes series whose "in range" amplitude is < min_amp σ (a_in for the
    upward burst, d_in for the drop). Returns (contrasts, excluded):
      in_out    : echo(in_range) − echo(out_range), plus the same difference on shift_sigma
      drop      : same for drop_in − drop_out
      kink      : [echo(0.95) − echo(1.25)] − [echo(0.5) − echo(0.75)]  (drop at the threshold)
    All on paired data (same series, in series order), 95% bootstrap CI with
    seed = group_seed(model, P, label, contrast)."""
    import pandas as pd

    def ci(x, key):
        rng = np.random.default_rng(group_seed(*key))
        idx = rng.integers(0, len(x), size=(n_boot, len(x)))
        m = x[idx].mean(axis=1)
        return x.mean(), np.quantile(m, 0.025), np.quantile(m, 0.975)

    def wide(g, col):
        return g.pivot_table(index="series", columns="key", values=col)

    out = []
    for (m, P, lab), g in df.groupby(["model", "period", "label"]):
        g = g.assign(key=np.where(g["variant"] == "sweep", "x" + g["mult"].astype(str), g["variant"]))
        up_ok = g[g["a_in"] >= min_amp]
        dn_ok = g[g["d_in"] >= min_amp]
        contrasts = []
        if len(up_ok):
            e, s = wide(up_ok, "echo"), wide(up_ok, "shift_sigma")
            contrasts += [("in_out_echo", (e["in_range"] - e["out_range"]).dropna().values),
                          ("in_out_shift", (s["in_range"] - s["out_range"]).dropna().values),
                          ("kink", ((e["x0.95"] - e["x1.25"]) - (e["x0.5"] - e["x0.75"])).dropna().values)]
        if len(dn_ok):
            e, s = wide(dn_ok, "echo"), wide(dn_ok, "shift_sigma")
            contrasts += [("drop_in_out_echo", (e["drop_in"] - e["drop_out"]).dropna().values),
                          ("drop_in_out_shift", (s["drop_in"] - s["drop_out"]).dropna().values)]
        for cname, x in contrasts:
            if len(x) >= 5:
                mean, lo, hi = ci(np.asarray(x, dtype=float), (m, P, lab, cname))
                out.append(dict(model=m, period=P, label=lab, contrast=cname, n=len(x),
                                mean=mean, ci_lo=lo, ci_hi=hi))
    # how many series were excluded: does not depend on the model, so we take a single model (the first
    # model of the rule that is present)
    ref = next((m for m in RULE_MODELS if m in set(df["model"])), df["model"].iloc[0])
    one = df[df["model"] == ref].drop_duplicates(["period", "pos", "series"])
    excl = (one.assign(up_excl=one["a_in"] < min_amp, dn_excl=one["d_in"] < min_amp)
               .groupby(["period", "pos"])
               .agg(level=("level", "mean"), up_excluded=("up_excl", "sum"),
                    drop_excluded=("dn_excl", "sum"), n=("series", "count")).reset_index())
    return pd.DataFrame(out), excl


AMP_BINS = (0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 10.0)


def upward_rows(df, bins=AMP_BINS):
    """Upward bursts of the plausibility rows with a finite echo and an amplitude inside
    the bins (bins[0], bins[-1]] (used by position_r2 and the dose figure)."""
    amp = df["amp"]
    return df[(df["direction"] > 0) & (amp > bins[0]) & (amp <= bins[-1])
              & np.isfinite(df["echo"])].copy()


def position_r2(df, bins=AMP_BINS):
    """How much does position (trough/slope/peak) explain AFTER we already know the amplitude?

    Two linear regressions on individual rows (one series at one amplitude):
      R² amplitude            : echo ~ amplitude bin (0/1 variables)
      R² amplitude + position : same, plus the position label
    Small ΔR² = the curves overlap: the echo depends on size, not on the range.
    (r2_amp_pos = R² amplitude + position.) Rows outside the bins are dropped:
    without a bin they would have no intercept, and R² would then depend on
    which label is the reference (i.e. on the label names)."""
    import pandas as pd
    out = []
    df = df[(df["amp"] > bins[0]) & (df["amp"] <= bins[-1])]
    for (m, P), g in df.groupby(["model", "period"]):
        b = pd.cut(g["amp"], bins).astype(str)
        X1 = pd.get_dummies(b, dtype=float)
        X2 = pd.concat([X1, pd.get_dummies(g["label"], drop_first=True, dtype=float)], axis=1)
        y = g["echo"].values

        def r2(X):
            beta, *_ = np.linalg.lstsq(X.values, y, rcond=None)
            return 1 - ((y - X.values @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        r_a, r_ap = r2(X1), r2(X2)
        out.append(dict(model=m, period=P, r2_amp=r_a, r2_amp_pos=r_ap, delta_r2=r_ap - r_a, n=len(g)))
    return pd.DataFrame(out)
