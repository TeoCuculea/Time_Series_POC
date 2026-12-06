"""H4: one-off vs. recurrent anomaly (--h4). Design: docs/H4_design.md (pre-registered)."""

import numpy as np

from .paths import res_path
from .baselines import (batchify, context_parrot, context_parrot_fullP, fill_nan_seasonal,
                        seasonal_mean, seasonal_median, seasonal_naive)
from .data import layout, make_series, make_twins_repeated, proportional_configs, repair
from .metrics import bootstrap_ci, echo_ratio, group_seed, mean_ci_table, split_q
from .models import Forecaster

# 3 remedies, applied to the most recent occurrence only
H4_REMEDIES = ("untreated", "nan_mask", "seasonal_med3")
# 4 values: one-off (1) ... every period of the 8-period context (8)
H4_MS = (1, 2, 4, 8)

# How each model sees the NaN of nan_mask (see the design, section 5)
NAN_HANDLING = {
    "chronos_bolt_small": "native", "chronos_bolt_base": "native", "chronos_2": "native",
    "chronos_t5_small": "native", "tirex": "native",
    "moirai_2_small": "causal_mean_fill", "timesfm_2p5": "linear_interp",
    "seasonal_naive": "seasonal_fill", "context_parrot": "seasonal_fill",
    "parrot_fullP": "seasonal_fill", "seasonal_mean": "nan_aware", "seasonal_median": "nan_aware",
}
BASELINES = ("seasonal_naive", "seasonal_mean", "seasonal_median", "context_parrot", "parrot_fullP")


def h4_baselines(P) -> dict[str, Forecaster]:
    """The 5 baselines; naive and parroting get NaN filled from the previous period."""
    def filled(fn, *args):
        return lambda batch, h: np.array([fn(fill_nan_seasonal(c, P), h, *args) for c in batch])
    return {
        "seasonal_naive": filled(seasonal_naive, P),
        "seasonal_mean": batchify(seasonal_mean, P),        # nanmean when there is NaN
        "seasonal_median": batchify(seasonal_median, P),    # nanmedian when there is NaN
        "context_parrot": filled(context_parrot),
        "parrot_fullP": filled(context_parrot_fullP, P),
    }


def h4_test(forecasters: dict[str, Forecaster], periods=(24, 48), ms=H4_MS, remedies=H4_REMEDIES,
            n_series=100, amp=5, frac=0.5, n_periods_ctx=8, baselines=True):
    """Echo of a burst repeated in the last m periods, after each remedy (one row per series).

    Occurrence j (j = 1 most recent) starts at C − j·P + offset; the remedy touches
    only occurrence 1. Echo = (forecast − clean forecast) / deviation of ONE occurrence,
    in the window [offset, offset + L). baselines=True adds the 5 baselines."""
    rows = []
    for P in periods:
        cfg = proportional_configs(P, [("burst", frac)])[0]
        L, off = cfg.L, cfg.offset
        C = n_periods_ctx * P
        _, lo, hi = layout(C, P, 1, off, L)
        starts = [layout(C, P, j, off, L)[0] for j in range(1, max(ms) + 1)]
        clean = np.array([make_series(C, P, seed=s) for s in range(n_series)])
        batches = {}
        for m in ms:
            tw = make_twins_repeated(clean, starts[:m], L, "burst", amp, lo, hi)
            for how in remedies:
                batches[m, how] = (np.array([repair(y, tw.start, L, how, P) for y in tw.anom]), tw.inj)
        models = {**(h4_baselines(P) if baselines else {}), **forecasters}
        for name, f in models.items():
            med_c = split_q(f(clean, P))[0]
            for (m, how), (x, inj) in batches.items():
                med_a = split_q(f(x, P))[0]
                for i in range(n_series):
                    e, e_abs, ctrl = echo_ratio(med_a[i], med_c[i], lo, hi, inj[i])
                    rows.append(dict(model=name, period=P, L=L, offset=off, amp=amp, m=m,
                                     remedy=how, series=i, echo=e, echo_abs=e_abs, control=ctrl))
    return rows


# ---------------------------------------------------------------- gate (before trusting the TSFMs)

def median_theory_mc(period, ms=H4_MS, n_series=100, amp=5, frac=0.5, n_periods_ctx=8,
                     noise=0.1, n_rep=4000, seed=0):
    """Expected echo of the median-based rows (Amendment 1), by Monte Carlo WITHOUT a model.

    Per phase point of the window, the 8 periods hold only noise (sd `noise`, as in
    make_series) plus, in the m most recent periods, the real bump of each series
    (amp·σ_series·Hann). Same remedies as in h4_test, written independently:
      median × untreated / nan_mask / seasonal_med3, naive × seasonal_med3.
    Returns {(model, remedy): {m: expected echo}}, averaged over the n_series series."""
    rng = np.random.default_rng(seed)
    cfg = proportional_configs(period, [("burst", frac)])[0]
    L = cfg.L
    w = np.hanning(L + 2)[1:-1]
    C = n_periods_ctx * period
    sig = np.array([make_series(C, period, seed=s).std() for s in range(n_series)])
    acc = {}
    for i in range(n_series):
        bump = amp * sig[i] * w                                  # (L,)
        inj = bump.mean()
        z = noise * rng.standard_normal((n_rep, n_periods_ctx, L))  # period 0 = most recent
        med_clean = np.median(z, axis=1)
        for m in ms:
            x = z.copy()
            x[:, :m] += bump
            rep3 = np.median(x[:, 1:4], axis=1)                  # seasonal_med3 of period 0
            x3 = x.copy()
            x3[:, 0] = rep3
            vals = {("seasonal_median", "untreated"): np.median(x, axis=1) - med_clean,
                    ("seasonal_median", "nan_mask"): np.median(x[:, 1:], axis=1) - med_clean,
                    ("seasonal_median", "seasonal_med3"): np.median(x3, axis=1) - med_clean,
                    ("seasonal_naive", "seasonal_med3"): rep3 - z[:, 0]}
            for key, d in vals.items():
                acc.setdefault(key, {}).setdefault(m, []).append(d.mean() / inj)
    return {key: {m: float(np.mean(v)) for m, v in d.items()} for key, d in acc.items()}



# Theoretical baseline echoes (design, section 4): (model, remedy) -> {m: value}, tolerance 0.02.
# The rows with a median come from median_theory_mc (Amendment 1), tolerance 0.01.
THEORY = {
    ("seasonal_naive", "untreated"): {1: 1, 2: 1, 4: 1, 8: 1},
    ("seasonal_naive", "nan_mask"): {1: 0, 2: 1, 4: 1, 8: 1},
    ("seasonal_mean", "untreated"): {1: 1 / 8, 2: 2 / 8, 4: 4 / 8, 8: 1},
    ("seasonal_mean", "nan_mask"): {1: 0, 2: 1 / 7, 4: 3 / 7, 8: 1},
    ("seasonal_mean", "seasonal_med3"): {1: 0, 2: 1 / 8, 4: 4 / 8, 8: 1},
}
TOL_THEORY, TOL_MEDIAN = 0.02, 0.01


def h4_gate(df, grid2_csv=res_path("grid2.csv"), h3_csv=(res_path("h3.csv"), res_path("h3_moirai.csv"), res_path("h3_t5.csv")),
            tol_same=1e-6):
    """The gate from the design. Returns a list of (check, ok, detail).

    1. baselines within the tolerances of THEORY (0.02) and of the median rows computed
       by median_theory_mc (0.01, Amendment 1); parroting at m = 8 untreated ≥ 0.9;
    2. m = 1 untreated == grid2 (burst P/2, 5σ, k = 1), series by series, every model in both;
    3. m = 1 nan_mask == h3 (nan_mask, amp 5, k = 1), series by series (h3_csv: one file or
       several, e.g. h3.csv + h3_moirai.csv; missing files are skipped)."""
    import os
    import pandas as pd
    out = []
    mean = df.groupby(["model", "period", "remedy", "m"])["echo"].mean()
    for P in sorted(df["period"].unique()):
        if ("seasonal_naive", P, "untreated", 1) not in mean:
            continue                                   # no baselines in this file
        rows = [(key, want, TOL_THEORY) for key, want in THEORY.items()]
        rows += [(key, want, TOL_MEDIAN) for key, want in median_theory_mc(P).items()]
        for (model, how), want, tol in rows:
            got = {m: mean[model, P, how, m] for m in want}
            err = max(abs(got[m] - want[m]) for m in want)
            out.append((f"{model} {how} P={P}", err <= tol,
                        "m=1,2,4,8: " + ", ".join(f"{got[m]:.3f}" for m in want)
                        + f" (theory {', '.join(f'{want[m]:.3f}' for m in want)}; max |err| {err:.3f})"))
    for model in ("context_parrot", "parrot_fullP"):
        for P in sorted(df["period"].unique()):
            if (model, P, "untreated", 8) in mean:
                v = mean[model, P, "untreated", 8]
                out.append((f"{model} untreated m=8 P={P}", v >= 0.9, f"{v:.3f} (theory ≥ 0.9)"))
    key = ["model", "period", "series"]
    h3_files = [h3_csv] if isinstance(h3_csv, str) else list(h3_csv)
    h3 = pd.concat([pd.read_csv(f) for f in h3_files if os.path.exists(f)])
    for name, ref_df, sel, how in (
            ("grid2", pd.read_csv(grid2_csv), lambda g: g[(g.kind == "burst") & (g.len_frac == 0.5) & (g.amp == 5) & (g.k == 1)], "untreated"),
            ("h3", h3, lambda g: g[(g.variant == "nan_mask") & (g.amp == 5) & (g.k == 1)], "nan_mask")):
        ref = sel(ref_df)[key + ["echo"]]
        new = df[(df.m == 1) & (df.remedy == how)][key + ["echo"]]
        j = new.merge(ref, on=key, suffixes=("", "_ref"))
        for model, g in j.groupby("model"):
            d = (g["echo"] - g["echo_ref"]).abs().max()
            out.append((f"m=1 {how} == {name}: {model}", d <= tol_same and len(g) == len(new[new.model == model]),
                        f"{len(g)} series, max |diff| {d:.1e}"))
    return out


# ---------------------------------------------------------------- summary and decision rule

def h4_summary(df, n_boot=5000, f_band=0.15, k_min_base=0.5, k_ratio=0.8):
    """One row per model × P × remedy: E1, E2, E4, E8 with 95% CI, the F / K verdicts.

    F (filters the one-off event): CI of E1 inside [−f_band, f_band] (not for untreated).
    K (keeps the good pattern): if E8(untreated) ≥ k_min_base, lower CI of
    E8(remedy) / E8(untreated) ≥ k_ratio (paired bootstrap, same series); else n/a.
    nan_handling: how the model sees the NaN of nan_mask (NAN_HANDLING)."""
    import pandas as pd
    tab = mean_ci_table(df, ["model", "period", "remedy", "m"], "echo")
    rows = []
    for (model, P, how), g in tab.groupby(["model", "period", "remedy"], sort=False):
        r = dict(model=model, period=P, remedy=how, nan_handling=NAN_HANDLING.get(model, "?"))
        for _, x in g.sort_values("m").iterrows():
            m = int(x["m"])
            r[f"E{m}"], r[f"E{m}_lo"], r[f"E{m}_hi"] = x["mean"], x["ci_lo"], x["ci_hi"]
        if how == "untreated":
            r.update(F=None, K_applies=None, ratio8=np.nan, ratio8_lo=np.nan, ratio8_hi=np.nan, K=None)
        else:
            r["F"] = bool(-f_band <= r["E1_lo"] and r["E1_hi"] <= f_band)
            sel = (df.model == model) & (df.period == P) & (df.m == 8)
            base = df[sel & (df.remedy == "untreated")].sort_values("series")["echo"].values
            v = df[sel & (df.remedy == how)].sort_values("series")["echo"].values
            r["K_applies"] = bool(base.mean() >= k_min_base)
            rng = np.random.default_rng(group_seed(model, P, how, "K"))
            idx = rng.integers(0, len(v), size=(n_boot, len(v)))
            ratios = v[idx].mean(axis=1) / base[idx].mean(axis=1)
            r["ratio8"] = v.mean() / base.mean()
            r["ratio8_lo"], r["ratio8_hi"] = np.quantile(ratios, 0.025), np.quantile(ratios, 0.975)
            r["K"] = bool(r["ratio8_lo"] >= k_ratio) if r["K_applies"] else None
        rows.append(r)
    return pd.DataFrame(rows)


def h4_verdict(summ, remedy):
    """Per-remedy verdict over the TSFM cells (baselines excluded), as in the design.

    "destroys the good pattern" if K fails in at least half of the cells where F holds
    and K applies. Returns (verdict, counted cells, listed-only cells)."""
    s = summ[(summ.remedy == remedy) & ~summ.model.isin(BASELINES)]
    counted = s[(s.F == True) & (s.K_applies == True)]     # noqa: E712 (None / bool column)
    listed = s.drop(counted.index)
    if not len(counted):
        return "no cell where F holds and K applies", counted, listed
    fails = int((counted.K == False).sum())                 # noqa: E712
    verdict = "destroys" if fails >= len(counted) / 2 else "keeps"
    return f"{verdict} the good pattern (K fails in {fails} of {len(counted)} cells)", counted, listed


# ---------------------------------------------------------------- exploratory (not pre-registered)

NATIVE_NAN_KEYS = "small,base,c2,tirex,t5"    # the 5 models that receive NaN natively


def explore_interp_summary(df):
    """Exploratory, added after the H4 results (docs/H4_design.md): our linear interpolation
    on the most recent occurrence, m = 1 and 8. Per model × P: E1(interp), E8 and
    E8(interp) / E8(untreated), with 95% CI; no decision rule (the F / K columns are dropped)."""
    s = h4_summary(df)
    s = s[s.remedy == "interp"].drop(columns=["F", "K_applies", "K"])
    return s.reset_index(drop=True)