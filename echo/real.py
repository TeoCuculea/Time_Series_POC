"""Real-data pilot (SMARD 410, Germany): windows, exclusions, sample, gate, verdict.

Design: docs/REAL_design.md (pre-registered). All times are Europe/Berlin local time.
The data come from scripts/fetch_smard.py (data/real/smard_410_<region>.csv)."""

import numpy as np

from .paths import RESULT_DIRS
from .data import proportional_configs
from .metrics import group_seed, mean_ci_table
from .models import NAN_RULE

TZ = "Europe/Berlin"
RESULTS = RESULT_DIRS["real"]                # all pilot outputs (real_windows, real_A/, real_B/, reports)
# 5 regions, in the fixed order used by the sample draw
REGIONS = ("DE", "50Hertz", "Amprion", "TenneT", "TransnetBW")
P, N_CTX_DAYS = 24, 8                        # period (1 local day), context = 8 days = 192 h
C = P * N_CTX_DAYS
LAST_FORECAST_DAY = "2026-11-27"
ORIGIN_DAYS = (3, 4)                          # day of week of the origin, 2 values: Thursday, Friday
PER_CELL, PER_REGION = 2, 20                  # sample: 2 windows per region × month, 20 per region

# Public holidays 2026: national + regional (date -> Länder where it holds)
NATIONAL = ("2026-01-01", "2026-04-03", "2026-04-06", "2026-05-01", "2026-05-14", "2026-05-25",
            "2026-10-03", "2026-12-25", "2026-12-26")
REGIONAL = {"2026-01-06": {"BW", "BY", "ST"}, "2026-03-08": {"BE", "MV"},
            "2026-06-04": {"BW", "BY", "HE", "NW", "RP", "SL", "SN", "TH"},
            "2026-08-15": {"SL", "BY"}, "2026-09-20": {"TH"},
            "2026-10-31": {"BB", "HB", "HH", "MV", "NI", "SN", "ST", "SH", "TH"},
            "2026-11-01": {"BW", "BY", "NW", "RP", "SL"}, "2026-11-18": {"SN"}}
# Region -> Länder it touches (conservative: a regional holiday counts if it holds in any of them)
LAENDER = {"DE": {"BW", "BY", "BE", "BB", "HB", "HH", "HE", "MV", "NI", "NW", "RP", "SL", "SN", "ST",
                  "SH", "TH"},
           "50Hertz": {"BE", "BB", "HH", "MV", "SN", "ST", "TH"},
           "Amprion": {"NW", "RP", "SL", "HE", "BY", "BW", "NI"},
           "TenneT": {"SH", "NI", "HB", "HE", "BY"},
           "TransnetBW": {"BW"}}
DST_DAYS = ("2026-03-29", "2026-10-25")      # 23 h / 25 h days: break P = 24
EXTREME_WEEKS, EXTREME_MAD = 4, 5.0          # hour-of-week median over ±4 weeks, flag > 5 MAD


def _dates(xs):
    import pandas as pd
    return {pd.Timestamp(x).date() for x in xs}


def holidays(region):
    """Set of local dates that are holidays for the region (national + its Länder)."""
    return _dates(NATIONAL) | _dates(d for d, la in REGIONAL.items() if la & LAENDER[region])


def load_region(region, folder="data/real"):
    """Hourly series of one region (pandas Series, index = Europe/Berlin local time)."""
    import pandas as pd
    d = pd.read_csv(f"{folder}/smard_410_{region}.csv")
    idx = pd.to_datetime(d["utc"], utc=True).dt.tz_convert(TZ)
    return pd.Series(d["mwh"].values, index=pd.DatetimeIndex(idx), name=region)


def extreme_flags(s, hol):
    """True for every hour whose residual from the same hour-of-week median is > 5 MAD.

    residual = value − median of the same (day of week, local hour) within ±4 weeks
    (|Δt| ≤ 28 days), holiday days left out of the median; MAD = 1.4826 · median |residual|
    over the non-holiday hours of the whole series. Missing hours are skipped (nanmedian)
    and are never flagged here: they have their own exclusion reason."""
    y = s.values.astype(float)
    t = s.index.as_unit("s").asi8                           # seconds (UTC), whatever the index unit
    how = s.index.day_of_week.values * 24 + s.index.hour.values
    is_hol = np.array([d in hol for d in s.index.date])
    med = np.full(len(y), np.nan)
    for h in np.unique(how):                                # 168 hour-of-week groups
        g = np.flatnonzero(how == h)
        near = np.abs(t[g][:, None] - t[g][None, :]) <= EXTREME_WEEKS * 7 * 86400
        pool = near & ~is_hol[g][None, :]
        for j, i in enumerate(g):
            med[i] = np.nanmedian(y[g][pool[j]])
    res = y - med
    mad = 1.4826 * np.nanmedian(np.abs(res[~is_hol]))
    return np.nan_to_num(np.abs(res), nan=0.0) > EXTREME_MAD * mad


def candidate_windows(data, last_forecast_day=LAST_FORECAST_DAY):
    """Every Thursday / Friday 00:00 origin with a full context, and why it is excluded.

    data: {region: Series from load_region}. One row per candidate: region, origin, month,
    week (ISO week of the origin = bootstrap cluster), i0 (row of the origin in the series),
    reasons ("" = eligible; otherwise comma-separated: holiday, dst, missing, extreme)."""
    import pandas as pd
    last = pd.Timestamp(last_forecast_day, tz=TZ)
    dst = _dates(DST_DAYS)
    rows = []
    for r in REGIONS:
        s = data[r]
        hol = holidays(r)
        ext = extreme_flags(s, hol)
        dates = s.index.date
        for i in np.flatnonzero((s.index.hour == 0) & np.isin(s.index.day_of_week, ORIGIN_DAYS)):
            o = s.index[i]
            if i < C or i + P > len(s) or o > last:
                continue
            w = slice(i - C, i + P)                         # context + forecast day
            days = set(dates[w])
            reasons = [name for name, bad in (("holiday", bool(days & hol)), ("dst", bool(days & dst)),
                                              ("missing", bool(np.isnan(s.values[w]).any())),
                                              ("extreme", bool(ext[w].any()))) if bad]
            iso = o.isocalendar()
            rows.append(dict(region=r, origin=o.strftime("%Y-%m-%d %H:%M"), month=o.month,
                             week=f"{iso[0]}-W{iso[1]:02d}", weekday=o.day_name(), i0=i,
                             reasons=",".join(reasons)))
    return pd.DataFrame(rows)


def select_windows(cand, seed=0, per_cell=PER_CELL, per_region=PER_REGION):
    """The balanced sample (docs/REAL_design.md, section 4): 2 per region × month, 20 per region.

    One generator default_rng(seed), used in a fixed order: regions in REGIONS order, months in
    calendar order, then the deficit draws. Inside a cell the second window comes from a
    different ISO week when possible."""
    import pandas as pd
    rng = np.random.default_rng(seed)
    ok = cand[cand["reasons"] == ""].sort_values(["region", "origin"])

    def pick(cell, used_weeks):
        """One window of the cell (random), preferring an ISO week not in used_weeks."""
        order = rng.permutation(len(cell))
        for j in order:
            if cell.iloc[j]["week"] not in used_weeks:
                return cell.index[j]
        return cell.index[order[0]]

    chosen = []
    for r in REGIONS:
        reg = ok[ok["region"] == r]
        picked = {}                                         # month -> list of row labels
        for m in sorted(reg["month"].unique()):
            cell = reg[reg["month"] == m]
            picked[m] = []
            for _ in range(min(per_cell, len(cell))):
                left = cell.drop(picked[m])
                picked[m].append(pick(left, set(cell.loc[picked[m], "week"])))
        while sum(map(len, picked.values())) < per_region:  # deficit: random cells of the region
            avail = [m for m in sorted(picked) if len(reg[reg["month"] == m]) > len(picked[m])]
            if not avail:
                break
            m = avail[rng.integers(len(avail))]
            cell = reg[reg["month"] == m]
            picked[m].append(pick(cell.drop(picked[m]), set(cell.loc[picked[m], "week"])))
        chosen += [i for m in sorted(picked) for i in picked[m]]
    out = ok.loc[chosen].sort_values(["region", "origin"]).reset_index(drop=True)
    return out[["region", "origin", "month", "week", "weekday", "i0"]]


def window_arrays(windows, data):
    """Clean contexts (n, 192) and the real forecast days (n, 24), in the rows' order."""
    ctx = np.array([data[r].values[i - C:i] for r, i in zip(windows["region"], windows["i0"])], dtype=float)
    truth = np.array([data[r].values[i:i + P] for r, i in zip(windows["region"], windows["i0"])], dtype=float)
    return ctx, truth


# ---------------------------------------------------------------- experiment A

# The 8 cells of A: burst P/2 (hours 05-16) and burst P (00-23) × 3σ, 5σ × k = 1, 2
A_CONFIGS = proportional_configs(P, [("burst", 0.5), ("burst", 1.0)])
A_AMPS, A_KS = (3, 5), (1, 2)
SD_METHODS = ("std", "mad")                  # main / robustness (not in the verdict)
# Exact gate values (any data): (model, k) -> expected echo
A_GATE = {("seasonal_naive", 1): 1.0, ("seasonal_naive", 2): 0.0,
          ("seasonal_mean", 1): 1 / 8, ("seasonal_mean", 2): 1 / 8}
GATE_TOL = 0.02


def real_A_rows(forecasters, windows, ctx, truth):
    """Experiment A, one row per model × cell × σ method × window (+ the clean-forecast MAE).

    Uses grid.run on the real contexts; adds region, origin, week (cluster) and sd_method."""
    from .grid import run
    from .metrics import split_q
    rows = []
    for sd in SD_METHODS:
        for row in run(forecasters, period=P, configs=A_CONFIGS, amps=A_AMPS, ks=A_KS,
                       clean=ctx, sd_method=sd):
            row["sd_method"] = sd
            rows.append(row)
    mae = {name: np.abs(split_q(f(ctx, P))[0] - truth).mean(axis=1) for name, f in forecasters.items()}
    meta = windows[["region", "origin", "week"]].to_dict("records")
    for row in rows:
        row.update(meta[row["series"]])
        row["mae_clean"] = mae[row["model"]][row["series"]]
    return rows


def real_A_gate(df):
    """Gate A: naive = 1 (k=1) / 0 (k=2), mean = 1/8, on EVERY window, tolerance 0.02.

    One check per baseline × cell × σ method. Returns rows (check, ok, detail)."""
    out = []
    keys = ["model", "sd_method", "len_frac", "amp", "k"]
    base = df[df["model"].isin({m for m, _ in A_GATE})]
    for (m, sd, lf, amp, k), g in base.groupby(keys):
        exp = A_GATE[m, k]
        dev = np.abs(g["echo"].values - exp).max()
        out.append(dict(check=f"{m} {sd} burst {lf}P {amp}sigma k={k} = {exp:.3f}", ok=bool(dev <= GATE_TOL),
                        detail=f"max |echo - {exp:.3f}| = {dev:.2e} over {len(g)} windows"))
    return out


def real_A_summary(df):
    """Mean echo + cluster-bootstrap CI (clusters = ISO weeks) per model × σ × cell, with
    n_clusters; plus the control and the clean MAE (same CI)."""
    import pandas as pd
    keys = ["model", "sd_method", "len_frac", "amp", "k"]
    tabs = [mean_ci_table(df, keys, m, cluster="week") for m in ("echo", "control")]
    one = df.drop_duplicates(["model", "series"])           # MAE does not depend on the cell
    tabs.append(mean_ci_table(one, ["model"], "mae_clean", cluster="week"))
    return pd.concat(tabs, ignore_index=True)


# Synthetic class at P = 24, burst P/2, 5σ, k = 1 (the grid2 rows, design section 7)
A_SYNTH = {"chronos_bolt_base": "above", "moirai_2_small": "above", "chronos_2": "above",
           "timesfm_2p5": "below", "tirex": "below", "chronos_bolt_small": "undecided"}
A_HIGH = ("chronos_bolt_small", "chronos_bolt_base", "moirai_2_small", "chronos_2")
A_LOW = ("tirex", "timesfm_2p5")
A_THRESHOLD = 0.3


def real_A_verdict(df, n_boot=5000, sd_method="std"):
    """Verdict A (design section 7) on burst P/2, 5σ, k = 1.

    sd_method: σ of the injection, 2 values: "std" (the pre-registered verdict), "mad" (the
    same rule on the robustness rows, reported only). Returns (table, text, D): per model mean,
    CI, n_clusters, real class, contradicts, replicates; D = high-group mean − low-group mean
    with a paired cluster-bootstrap CI."""
    import pandas as pd
    cell = df[(df["sd_method"] == sd_method) & (df["len_frac"] == 0.5) & (df["amp"] == 5) & (df["k"] == 1)]
    missing = [m for m in A_SYNTH if m not in set(cell["model"])]
    if missing:
        return None, f"verdict A not available: no rows for {missing}", None
    tab = mean_ci_table(cell[cell["model"].isin(A_SYNTH)], ["model"], "echo", cluster="week")
    t = A_THRESHOLD
    out = []
    for r in tab.itertuples():
        syn = A_SYNTH[r.model]
        real = "above" if r.ci_lo > t else "below" if r.ci_hi < t else "undecided"
        if syn == "above":
            contra, same_side = r.ci_hi < t, r.mean > t
        elif syn == "below":
            contra, same_side = r.ci_lo > t, r.mean < t
        else:                       # Bolt small: replicates unless its CI is entirely below 0.3
            contra, same_side = r.ci_hi < t, True
        repl = same_side and not contra
        out.append(dict(model=r.model, mean=r.mean, ci_lo=r.ci_lo, ci_hi=r.ci_hi, n=r.n,
                        n_clusters=r.n_clusters, synthetic=syn, real=real,
                        contradicts=bool(contra), replicates=bool(repl)))
    res = pd.DataFrame(out)
    ok = (not res["contradicts"].any()) and res["replicates"].sum() >= 5
    # D: same cluster resamples for every model (paired)
    weeks = np.array(sorted(cell["week"].unique()))
    pos = {w: j for j, w in enumerate(weeks)}
    sums, cnts = {}, {}
    for m in A_HIGH + A_LOW:
        g = cell[cell["model"] == m]
        j = g["week"].map(pos).values
        sums[m] = np.bincount(j, weights=g["echo"].values, minlength=len(weeks))
        cnts[m] = np.bincount(j, minlength=len(weeks)).astype(float)
    rng = np.random.default_rng(group_seed("real_A", "D") if sd_method == "std" else group_seed("real_A", "D", sd_method))
    idx = rng.integers(0, len(weeks), size=(n_boot, len(weeks)))
    boot = {m: sums[m][idx].sum(1) / cnts[m][idx].sum(1) for m in sums}
    full = {m: sums[m].sum() / cnts[m].sum() for m in sums}
    d = np.mean([full[m] for m in A_HIGH]) - np.mean([full[m] for m in A_LOW])
    db = np.mean([boot[m] for m in A_HIGH], axis=0) - np.mean([boot[m] for m in A_LOW], axis=0)
    D = dict(sd_method=sd_method, D=d, ci_lo=np.quantile(db, 0.025), ci_hi=np.quantile(db, 0.975), n_clusters=len(weeks))
    text = ("" if sd_method == "std" else f"[robustness, sigma = {sd_method}, not the verdict] ") + (
            f"A {'REPLICATES' if ok else 'does NOT replicate'}: {int(res['replicates'].sum())} of 6 replicate, "
            f"{int(res['contradicts'].sum())} contradict; D = {d:.3f} [{D['ci_lo']:.3f}; {D['ci_hi']:.3f}] "
            f"({'holds' if D['ci_lo'] > 0 else 'does not hold'}), {len(weeks)} clusters")
    return res, text, D


# ---------------------------------------------------------------- exploratory: threshold sensitivity

THRESHOLDS = (0.2, 0.3, 0.4)        # 3 thresholds of the class table; 0.3 = the pre-registered one


def echo_class(lo, hi, t):
    """Class of a CI vs. threshold t, as in verdict A, 3 values: above (lo > t), below (hi < t), undecided."""
    return "above" if lo > t else "below" if hi < t else "undecided"


def threshold_sensitivity(df, summary2_ci, thresholds=THRESHOLDS):
    """EXPLORATORY (not pre-registered; the verdicts at 0.3 do not change): the class of each TSFM at every
    threshold, burst P/2, 5σ, k = 1, echo, for 3 sources:
      synthetic   : H1, the rows of summary2_ci (P = 24 and 48, plain bootstrap CIs);
      real_std    : pilot A, σ = std of the context, cluster CIs computed as in real_A_verdict;
      real_mad    : pilot A, σ = MAD (the robustness rows), the same.
    df: the per-window rows of results/real/real_A/; summary2_ci: results/grid/summary2_ci.csv. TSFMs only
    (the registry, in its order; the pilot models that have rows). Rows with level, 2 values: model (mean,
    CI, class) / count (per source × P × threshold: n_above, n_below, n_undecided, n_models); status =
    exploratory on every row."""
    import pandas as pd
    from .models import MODELS
    order = [m.name for m in MODELS]
    s = summary2_ci[(summary2_ci.metric == "echo") & (summary2_ci.cfg == "burst_0.5") & (summary2_ci.amp == 5)
                    & (summary2_ci.k == 1) & summary2_ci.model.isin(order)]
    tabs = [s.assign(source="synthetic")[["source", "period", "model", "mean", "ci_lo", "ci_hi"]]]
    for sd in ("std", "mad"):
        cell = df[(df["sd_method"] == sd) & (df["len_frac"] == 0.5) & (df["amp"] == 5) & (df["k"] == 1)
                  & df["model"].isin(order)]
        t = mean_ci_table(cell, ["model"], "echo", cluster="week")       # the seeds of real_A_verdict
        tabs.append(t.assign(source=f"real_{sd}", period=P)[["source", "period", "model", "mean", "ci_lo", "ci_hi"]])
    base = pd.concat(tabs, ignore_index=True)
    src_order = ["synthetic", "real_std", "real_mad"]
    base = base.assign(so=base.source.map(src_order.index), o=base.model.map(order.index))
    base = base.sort_values(["so", "period", "o"], kind="stable").drop(columns=["so", "o"])
    rows = []
    for (src, per), g in base.groupby(["source", "period"], sort=False):
        for t in thresholds:
            cls = [echo_class(r.ci_lo, r.ci_hi, t) for r in g.itertuples()]
            rows += [dict(level="model", source=src, period=per, threshold=t, model=r.model, mean=r.mean,
                          ci_lo=r.ci_lo, ci_hi=r.ci_hi, cls=c) for r, c in zip(g.itertuples(), cls)]
            rows.append(dict(level="count", source=src, period=per, threshold=t, n_above=cls.count("above"),
                             n_below=cls.count("below"), n_undecided=cls.count("undecided"), n_models=len(cls)))
    out = pd.DataFrame(rows).rename(columns={"cls": "class"}).assign(status="exploratory")
    for c in ("n_above", "n_below", "n_undecided", "n_models"):
        out[c] = out[c].astype("Int64")
    return out[["status", "level", "source", "period", "threshold", "model", "mean", "ci_lo", "ci_hi", "class",
                "n_above", "n_below", "n_undecided", "n_models"]]


# ---------------------------------------------------------------- experiment B (design section 8)

# One-off (1) vs. every day of the 8-day context (8); 3 remedies on the most recent occurrence
B_MS = (1, 8)
B_REMEDIES = ("untreated", "nan_mask", "interp")
B_MAIN = tuple((m, how) for m in B_MS for how in B_REMEDIES)          # the 6 cells of the verdict
# Exploratory arm (Amendment 2, no role in the verdict): 4 cells (m, remedy)
B_EXPLORE = ((2, "untreated"), (2, "nan_mask"), (1, "seasonal_med3"), (2, "seasonal_med3"))
B_AMP = 5                                     # 5σ, σ = std of the clean context
# The 5 models that receive NaN natively (the verdict); Moirai / TimesFM are reported only
B_NATIVE = NAN_RULE      # chronos_bolt_small, chronos_bolt_base, chronos_2, tirex, chronos_t5_small
B_E8_MIN, B_K_RATIO, B_F_BAND = 0.5, 0.8, 0.15
B_GATE_TOL, B_GATE_NAN_TOL = 0.02, 1e-6       # untreated exact values / per-window nan_mask values


def real_B_layout():
    """(L, offset, starts, lo, hi) of burst P/2: starts[j-1] = occurrence j days before the
    origin (j = 1 most recent); [lo, hi) = the phase window in the forecast day (hours 05-16)."""
    from .data import layout
    cfg = A_CONFIGS[0]                                     # burst P/2, offset 5
    starts = [layout(C, P, j, cfg.offset, cfg.L)[0] for j in range(1, max(B_MS) + 1)]
    _, lo, hi = layout(C, P, 1, cfg.offset, cfg.L)
    return cfg.L, cfg.offset, starts, lo, hi


def real_B_batches(ctx, cells=B_MAIN + B_EXPLORE):
    """(m, remedy) -> (contexts, inj): burst P/2 at 5σ on the last m days, the remedy on day −1.

    cells: the (m, remedy) pairs, default the 6 verdict cells + the 4 exploratory ones (11
    batches per model with the clean one). inj = mean injected deviation of ONE occurrence
    (the most recent), per window."""
    from .data import make_twins_repeated, repair
    L, _, starts, lo, hi = real_B_layout()
    twins = {m: make_twins_repeated(ctx, starts[:m], L, "burst", B_AMP, lo, hi) for m in dict.fromkeys(m for m, _ in cells)}
    return {(m, how): (np.array([repair(y, twins[m].start, L, how, P) for y in twins[m].anom]), twins[m].inj)
            for m, how in cells}


def real_B_rows(forecasters, windows, ctx):
    """Experiment B, one row per model × m × remedy × window (echo, echo_abs, control),
    with region / origin / weekday / week (the cluster). 1 clean + 10 anomalous batches per
    model (6 verdict cells + 4 exploratory, Amendment 2)."""
    from .metrics import echo_ratio, split_q
    _, _, _, lo, hi = real_B_layout()
    batches = real_B_batches(ctx)
    meta = windows[["region", "origin", "weekday", "week"]].to_dict("records")
    rows = []
    for name, f in forecasters.items():
        med_c = split_q(f(ctx, P))[0]
        for (m, how), (x, inj) in batches.items():
            med_a = split_q(f(x, P))[0]
            for i in range(len(ctx)):
                e, e_abs, ctrl = echo_ratio(med_a[i], med_c[i], lo, hi, inj[i])
                rows.append(dict(model=name, period=P, m=m, remedy=how, series=i, echo=e, echo_abs=e_abs,
                                 control=ctrl, **meta[i]))
    return rows


def real_B_expected(ctx):
    """Expected echo of the 2 linear baselines on every window (section 9 + Amendment 2, item 4).

    untreated: naive 1 (m = 1, 2, 8), mean m/8 (exact on any data).
    nan_mask (day −1 masked; naive fills it from day −2, mean skips it), from the window's data:
      naive: [c₋₂ − c₋₁] / inj,  + 1 when day −2 carries the burst (m = 2, 8);
      mean:  [x̄7 − x̄8] / inj,   + (m − 1)/7 (the other occurrences among the 7 days left);
    seasonal_med3 (day −1 replaced by M = per-hour median of days −2, −3, −4 of the anomalous
    context): naive [M − c₋₁] / inj; mean [M − c₋₁] / (8 · inj) + (m − 1)/8.
    Brackets = means over the L hours of the occurrence; c₋ⱼ = clean day −j; x̄8 / x̄7 = per-hour
    means of the clean context over the 8 days / without day −1. Returns {(model, remedy, m): n values}."""
    L, _, starts, _, _ = real_B_layout()
    s = starts[0]
    n_days = C // P
    batches = real_B_batches(ctx, [(m, "untreated") for m in (1, 2, 8)])
    inj = batches[1, "untreated"][1]
    days = ctx.reshape(len(ctx), n_days, P)[:, :, s - (C - P):s - (C - P) + L]   # (n, 8 days, L hours)
    c1 = ctx[:, s:s + L]
    naive = (ctx[:, s - P:s - P + L] - c1).mean(axis=1) / inj
    mean = (days[:, :-1].mean(axis=1) - days.mean(axis=1)).mean(axis=1) / inj
    one = np.ones(len(ctx))
    out = {}
    for m in (1, 2, 8):
        out["seasonal_naive", "untreated", m] = one
        out["seasonal_mean", "untreated", m] = one * m / n_days
        out["seasonal_naive", "nan_mask", m] = naive + (m >= 2)
        out["seasonal_mean", "nan_mask", m] = mean + (m - 1) / (n_days - 1)
    for m in (1, 2):
        anom = batches[m, "untreated"][0]
        # s = start of the occurrence on day −1, so s − j·P (j = 1, 2, 3) are days −2, −3, −4
        M = np.median(np.stack([anom[:, s - j * P:s - j * P + L] for j in (1, 2, 3)]), axis=0)
        d = (M - c1).mean(axis=1) / inj
        out["seasonal_naive", "seasonal_med3", m] = d
        out["seasonal_mean", "seasonal_med3", m] = d / n_days + (m - 1) / n_days
    return out


def real_B_gate(df, ctx, a_df=None, tol_same=1e-6):
    """Gate B (+ Amendment 2). Rows: check, ok, expected (mean over windows), got (mean),
    max_dev, n, detail.

    1. naive / mean, untreated (m = 1, 2, 8): the exact values, tolerance 0.02 on EVERY window;
    2. naive / mean, nan_mask (m = 1, 2, 8) and seasonal_med3 (m = 1, 2): the per-window values
       of real_B_expected, tolerance 1e-6;
    3. (if a_df, the rows of experiment A) m = 1 untreated == A (burst P/2, 5σ, k = 1, σ std),
       window by window, for every model in both. Not gated: the mean deviation of the
       nan_mask rows from 0 / 1 (real_B_nan_deviation)."""
    import pandas as pd
    out = []
    exp = real_B_expected(ctx)
    for (model, how, m), want in exp.items():
        g = df[(df.model == model) & (df.remedy == how) & (df.m == m)].sort_values("series")
        if not len(g):
            continue
        got = g["echo"].values
        dev = np.abs(got - want).max()
        tol = B_GATE_TOL if how == "untreated" else B_GATE_NAN_TOL
        out.append(dict(check=f"{model} {how} m={m}", ok=bool(dev <= tol and len(got) == len(want)),
                        expected=want.mean(), got=got.mean(), max_dev=dev, n=len(got),
                        detail=f"tolerance {tol:g} on every window" + ("" if how == "untreated"
                                                                       else " (expected computed per window)")))
    if a_df is not None:
        key = ["model", "series"]
        a = a_df[(a_df.sd_method == "std") & (a_df.len_frac == 0.5) & (a_df.amp == 5) & (a_df.k == 1)]
        new = df[(df.m == 1) & (df.remedy == "untreated")]
        j = new[key + ["echo"]].merge(a[key + ["echo"]], on=key, suffixes=("", "_A"))
        for model, g in j.groupby("model"):
            d = (g["echo"] - g["echo_A"]).abs().max()
            out.append(dict(check=f"m=1 untreated == A: {model}", ok=bool(d <= tol_same and len(g) == (new.model == model).sum()),
                            expected=g["echo_A"].mean(), got=g["echo"].mean(), max_dev=d, n=len(g),
                            detail=f"window by window, tolerance {tol_same:g}"))
    return pd.DataFrame(out)


def real_B_nan_deviation(df):
    """Reported, not gated: mean echo of naive / mean with nan_mask minus the synthetic ideal
    (0 at m = 1, 1 at m = 8; the verdict cells), with the median and max |deviation|."""
    import pandas as pd
    out = []
    for model in ("seasonal_naive", "seasonal_mean"):
        for m in B_MS:
            e = df[(df.model == model) & (df.remedy == "nan_mask") & (df.m == m)]["echo"].values - (m == 8)
            if len(e):
                out.append(dict(model=model, m=m, mean_dev=e.mean(), median_abs_dev=np.median(np.abs(e)),
                                max_abs_dev=np.abs(e).max(), n=len(e)))
    return pd.DataFrame(out)


def _paired_cluster_boot(series_by_key, weeks, seed, n_boot=5000):
    """Same week resamples for every key: key -> array (n_boot,) of resampled means.

    series_by_key: key -> echo per window (same window order as weeks)."""
    ids, inv = np.unique(np.asarray(weeks), return_inverse=True)
    cnts = np.bincount(inv, minlength=len(ids)).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ids), size=(n_boot, len(ids)))
    den = cnts[idx].sum(axis=1)
    return {k: np.bincount(inv, weights=v, minlength=len(ids))[idx].sum(axis=1) / den
            for k, v in series_by_key.items()}


def real_B_summary(df, n_boot=5000):
    """One row per model × remedy: E1, E8 (cluster CIs, ISO weeks); for nan_mask / interp
    also F (CI of E1 inside [−0.15, 0.15], reported), K_applies (E8 untreated ≥ 0.5), the ratio
    E8(remedy) / E8(untreated) with a paired cluster-bootstrap CI and K (lower CI ≥ 0.8); for
    nan_mask also diff = ratio(nan_mask) − ratio(interp), paired, with its CI (condition ii)."""
    import pandas as pd
    df = df[[(m, how) in B_MAIN for m, how in zip(df["m"], df["remedy"])]]          # verdict cells only
    tab = mean_ci_table(df, ["model", "remedy", "m"], "echo", cluster="week").set_index(["model", "remedy", "m"])
    q = lambda b: (np.quantile(b, 0.025), np.quantile(b, 0.975))
    rows = []
    for model in dict.fromkeys(df["model"]):
        d = df[df.model == model]
        e8 = {how: d[(d.remedy == how) & (d.m == 8)].sort_values("series")
              for how in B_REMEDIES if ((d.remedy == how) & (d.m == 8)).any()}
        weeks = e8["untreated"]["week"].values
        boot = _paired_cluster_boot({h: g["echo"].values for h, g in e8.items()}, weeks,
                                    group_seed("real_B", model, "ratio"), n_boot)
        full = {h: g["echo"].mean() for h, g in e8.items()}
        ratio = {h: full[h] / full["untreated"] for h in e8}
        rboot = {h: boot[h] / boot["untreated"] for h in e8}
        for how in B_REMEDIES:
            if (model, how, 1) not in tab.index:
                continue
            r = dict(model=model, remedy=how, native_nan=model in B_NATIVE)
            for m in B_MS:
                x = tab.loc[(model, how, m)]
                r[f"E{m}"], r[f"E{m}_lo"], r[f"E{m}_hi"] = x["mean"], x["ci_lo"], x["ci_hi"]
            r["n"], r["n_clusters"] = int(x["n"]), int(x["n_clusters"])
            if how != "untreated":
                r["F"] = bool(-B_F_BAND <= r["E1_lo"] and r["E1_hi"] <= B_F_BAND)
                r["K_applies"] = bool(full["untreated"] >= B_E8_MIN)
                r["ratio8"] = ratio[how]
                r["ratio8_lo"], r["ratio8_hi"] = q(rboot[how])
                r["K"] = bool(r["ratio8_lo"] >= B_K_RATIO) if r["K_applies"] else None
            if how == "nan_mask" and "interp" in ratio:
                r["diff_interp"] = ratio["nan_mask"] - ratio["interp"]
                r["diff_lo"], r["diff_hi"] = q(rboot["nan_mask"] - rboot["interp"])
            rows.append(r)
    return pd.DataFrame(rows)


def real_B_verdict(summ):
    """Verdict B (design section 8 + Amendment 1, item 3) from real_B_summary.

    Applicable: the native-NaN models with E8(untreated) ≥ 0.5. Per applicable model:
    (i) lower CI of the nan_mask ratio ≥ 0.8; (ii) lower CI of ratio(nan_mask) − ratio(interp) > 0.
    REPLICATES if at most one applicable model fails; does NOT replicate if 2 or more fail;
    INCONCLUSIVE if fewer than 3 models are applicable. Returns (table, text)."""
    import pandas as pd
    s = summ[(summ.remedy == "nan_mask") & summ.model.isin(B_NATIVE)]
    missing = [m for m in B_NATIVE if m not in set(s.model)]
    if missing:
        return None, f"verdict B not available: no rows for {missing}"
    out = []
    for r in s.itertuples():
        i_ok, ii_ok = bool(r.ratio8_lo >= B_K_RATIO), bool(r.diff_lo > 0)
        out.append(dict(model=r.model, E8_untreated=summ[(summ.model == r.model) & (summ.remedy == "untreated")]["E8"].iloc[0],
                        applicable=bool(r.K_applies), ratio8=r.ratio8, ratio8_lo=r.ratio8_lo, i=i_ok,
                        diff_interp=r.diff_interp, diff_lo=r.diff_lo, ii=ii_ok,
                        passes=(i_ok and ii_ok) if r.K_applies else None))
    res = pd.DataFrame(out)
    app = res[res.applicable]
    fails = int((app.passes == False).sum())                 # noqa: E712
    if len(app) < 3:
        word = "is INCONCLUSIVE"
    else:
        word = "REPLICATES" if fails <= 1 else "does NOT replicate"
    text = (f"B {word}: {len(app)} of {len(B_NATIVE)} native-NaN models applicable "
            f"(E8 untreated >= {B_E8_MIN}), {len(app) - fails} pass (i) and (ii), {fails} fail")
    return res, text


def real_B_caption(text, width=46):
    """The verdict box of figures/real/real_B.png: the verdict text of real_B_verdict without its
    "(E8 untreated >= ...)" part, wrapped at `width` characters. (Until 13 Dec 2026 it was cut with
    text.split("), ")[1], which also matched "(ii), " and dropped ")" and ", 0 fail".)"""
    import re
    import textwrap
    return textwrap.fill(re.sub(r" \(E8 [^)]*\)", "", text), width)


def real_B_explore(df, n_boot=5000):
    """Exploratory arm (Amendment 2), no role in the verdict. Rows (kind, model, cell, mean,
    ci_lo, ci_hi, n, n_clusters):
      kind "E": E1 / E2 per remedy (untreated, nan_mask, seasonal_med3; cluster CIs);
      kind "med3 - nan_mask": E(seasonal_med3) − E(nan_mask) at m = 1 and 2, paired cluster bootstrap;
      kind "E1 med3 by origin": E1 with seasonal_med3, Thursday / Friday origins (cluster CIs)."""
    import pandas as pd
    cells = [(1, "untreated"), (1, "nan_mask"), *B_EXPLORE]
    d = df[[(m, how) in cells for m, how in zip(df["m"], df["remedy"])]]
    out = []
    tab = mean_ci_table(d, ["model", "remedy", "m"], "echo", cluster="week")
    for r in tab.itertuples():
        out.append(dict(kind="E", model=r.model, cell=f"E{int(r.m)} {r.remedy}", mean=r.mean, ci_lo=r.ci_lo,
                        ci_hi=r.ci_hi, n=r.n, n_clusters=r.n_clusters))
    for model in dict.fromkeys(d["model"]):
        g = d[d.model == model]
        for m in (1, 2):
            a = g[(g.m == m) & (g.remedy == "seasonal_med3")].sort_values("series")
            b = g[(g.m == m) & (g.remedy == "nan_mask")].sort_values("series")
            if not (len(a) and len(b)):
                continue
            boot = _paired_cluster_boot({"a": a["echo"].values, "b": b["echo"].values}, a["week"].values,
                                        group_seed("real_B_explore", model, m), n_boot)
            diff = boot["a"] - boot["b"]
            out.append(dict(kind="med3 - nan_mask", model=model, cell=f"E{m}",
                            mean=a["echo"].mean() - b["echo"].mean(), ci_lo=np.quantile(diff, 0.025),
                            ci_hi=np.quantile(diff, 0.975), n=len(a), n_clusters=a["week"].nunique()))
    med = d[(d.m == 1) & (d.remedy == "seasonal_med3")]
    tab = mean_ci_table(med, ["model", "weekday"], "echo", cluster="week")
    for r in tab.itertuples():
        out.append(dict(kind="E1 med3 by origin", model=r.model, cell=f"E1 seasonal_med3, {r.weekday}",
                        mean=r.mean, ci_lo=r.ci_lo, ci_hi=r.ci_hi, n=r.n, n_clusters=r.n_clusters))
    return pd.DataFrame(out)
