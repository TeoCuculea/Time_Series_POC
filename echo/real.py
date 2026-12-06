"""Real-data pilot (SMARD 410, Germany): windows, exclusions, sample, gate, verdict.

Design: docs/REAL_design.md (pre-registered). All times are Europe/Berlin local time.
The data come from scripts/fetch_smard.py (data/real/smard_410_<region>.csv)."""

import numpy as np

from .data import proportional_configs
from .metrics import group_seed, mean_ci_table

TZ = "Europe/Berlin"
RESULTS = "results/real"                      # all pilot outputs (real_windows, real_A*, later real_B*)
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


# Synthetic class at P = 24, burst P/2, 5σ, k = 1 (results/grid2.csv, design section 7)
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
