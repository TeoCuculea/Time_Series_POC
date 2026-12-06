"""Experiment grids (--grid, --grid2) and their summary."""

import numpy as np

from .paths import res_path
from .data import AnomalyConfig, inject, layout, make_series, make_twins, proportional_configs
from .metrics import echo_ratio, exceedance, split_q, width_change
from .models import Forecaster


def run(forecasters: dict[str, Forecaster], period=24, n_periods_ctx=8, horizon=None,
        kinds=("spike", "burst"), amps=(3, 5, 10), ks=(1, 2), n_series=30, offset=5,
        burst_len=6, configs=None, clean=None, sd_method="std"):
    """Return a list of rows (dict) with the echo ratio per series.

    configs: list of AnomalyConfig(kind, L, offset). If missing, it is built from
    kinds / burst_len / offset, as before (fixed lengths in steps).
    clean: given clean contexts (n, n_periods_ctx * period), e.g. real windows; None =
    the synthetic make_series(seed=0..n_series-1), as before. Row "series" = row of clean.
    sd_method: scale of the amplitude, 2 values: "std" (default) / "mad" (see series_scale)."""
    horizon = horizon or period          # forecast length = one period P
    C = n_periods_ctx * period           # context length: 8 periods
    if configs is None:
        # no configs = old --grid: fixed lengths in steps, the same at every P
        # (spike = 1 step, burst = 6 steps); --grid2 passes lengths proportional to P
        # configs form - AnomalyConfig(type, length, offset)
        configs = [AnomalyConfig(kind, 1 if kind == "spike" else burst_len, offset) for kind in kinds]
    rows = []
    # the clean series (n_series: 100 in --grid2) do not depend on the anomaly, so they
    # are built once, and each model forecasts them only once (on first use)
    if clean is None:
        clean = np.array([make_series(C, period, seed=s) for s in range(n_series)])
    else:
        clean = np.asarray(clean, dtype=float)
        assert clean.shape[1] == C, f"clean contexts must have {C} steps"
        n_series = len(clean)
    clean_fc = {}                        # model name -> (median, q10, q90) of the clean series
    for cfg in configs:                  # 4 in --grid2: burst P/4, burst P/2, burst P, level P
        kind, L, off = cfg.kind, cfg.L, cfg.offset
        for amp in amps:                 # 3 values: 3, 5, 10 (std devs of the series)
            for k in ks:                 # 2 values: 1, 2 (periods before the forecast)
                # start = anomaly start in the context; [lo, hi) = echo window in the horizon
                start, lo, hi = layout(C, period, k, off, L)
                assert hi <= horizon and start + L <= C, "anomaly/window would be cut off"
                # twins: clean series s and the same series + anomaly
                tw = make_twins(clean, start, L, kind, amp, lo, hi, sd_method, period)
                inj = tw.inj
                # each model forecasts all anomalous twins in one batch
                for name, f in forecasters.items():
                    if name not in clean_fc:
                        clean_fc[name] = split_q(f(clean, horizon))
                    med_c, q10_c, q90_c = clean_fc[name]
                    med_a, q10_a, q90_a = split_q(f(tw.anom, horizon))
                    for i in range(n_series):    # one row per series
                        r_in, r_abs, r_out = echo_ratio(med_a[i], med_c[i], lo, hi, inj[i]) # echo, echo_abs, control
                        row = dict(model=name, period=period, kind=kind, L=L,
                                   len_frac=round(L / period, 3), offset=off,
                                   amp=amp, k=k, series=i, echo=r_in,
                                   echo_abs=r_abs, control=r_out,
                                   echo_q90=np.nan, width_in=np.nan, width_out=np.nan,
                                   width_abs_in=np.nan, width_abs_out=np.nan)
                        if q90_c is not None:   # only TSFMs have an interval
                            row["echo_q90"] = echo_ratio(q90_a[i], q90_c[i], lo, hi, inj[i])[0]
                            (row["width_in"], row["width_out"],
                             row["width_abs_in"], row["width_abs_out"]) = width_change(
                                q10_a[i], q90_a[i], q10_c[i], q90_c[i], lo, hi, inj[i])
                        rows.append(row)
    return rows


def summarize(rows):
    """Mean echo + share of series with a large echo (> 0.5).

    The second column separates two mechanisms with the same mean:
      - averaging over periods: every series has echo ~0.125, so frac_high = 0
      - copying (parroting): some series have echo 1, others 0, so frac_high > 0
    """
    import pandas as pd
    df = pd.DataFrame(rows)
    df["high"] = df["echo"] > 0.5        # True / False per series
    # one group = one (model, P, kind, L, k, amp) = the 100 series of one combination
    keys = [c for c in ["model", "period", "kind", "L", "k", "amp"] if c in df]
    # new column = (source column, function); the mean of True/False = share of True
    agg = dict(echo=("echo", "mean"), echo_abs=("echo_abs", "mean"),
               frac_high=("high", "mean"), control=("control", "mean"))
    for c in ("echo_q90", "width_in", "width_out", "width_abs_in", "width_abs_out"):
        if c in df:
            agg[c] = (c, "mean")
    return df.groupby(keys).agg(**agg).round(3)


def add_exceedance(df, n_periods_ctx=8):
    """Add exceed_frac and exceed_max to every row of grid2.csv.

    Runs no model: the series are rebuilt exactly from the seed (make_series
    and inject are deterministic). Exceedance does not depend on the model,
    so we compute it once per (P, kind, L, offset, amp, k, series)."""
    import pandas as pd
    keys = ["period", "kind", "L", "offset", "amp", "k", "series"]
    rows = []
    # every series appears once per model; drop_duplicates keeps each one only once
    for P, kind, L, off, amp, k, s in df[keys].drop_duplicates().itertuples(index=False):
        C = n_periods_ctx * P
        start, _, _ = layout(C, P, k, off, L)
        clean = make_series(C, P, seed=s)
        anom = inject(clean, start, L, kind, amp)
        ef, em = exceedance(clean, anom, start, L)
        rows.append(dict(period=P, kind=kind, L=L, offset=off, amp=amp, k=k, series=s,
                         exceed_frac=ef, exceed_max=em))
    # LEFT JOIN on the keys: every row of df (all models) gets the values of its series
    return df.merge(pd.DataFrame(rows), on=keys, how="left")


def parrot_agreement(df, parrots=("context_parrot", "parrot_fullP"), len_fracs=(0.5, 1.0), amp=5, k=1,
                     n_boot=5000):
    """Does a TSFM copy on the same series as context parroting? (grid2.csv, burst, CPU only)

    Per TSFM × parroting variant × P × length: Spearman ρ between the two echoes, series by
    series, with a paired bootstrap 95% CI (seed = group_seed of the group); n_high = series
    with model echo > 0.5; share_parrot_high = of these, the share with parroting echo > 0.5;
    base_parrot_high = the same share over all series (what chance alone would give)."""
    import pandas as pd
    from .metrics import group_seed
    g = df[(df["kind"] == "burst") & df["len_frac"].isin(len_fracs) & (df["amp"] == amp) & (df["k"] == k)]
    wide = g.pivot_table(index=["period", "len_frac", "series"], columns="model", values="echo")
    tsfms = [m for m in wide.columns if m not in parrots and not m.startswith("seasonal_")]
    rows = []
    for (P, lf), w in wide.groupby(level=["period", "len_frac"]):
        for m in tsfms:
            for q in parrots:
                x, y = w[m].values, w[q].values
                rx, ry = pd.Series(x).rank().values, pd.Series(y).rank().values
                rho = np.corrcoef(rx, ry)[0, 1]
                rng = np.random.default_rng(group_seed(m, q, P, lf))
                boots = []
                for _ in range(n_boot):
                    i = rng.integers(0, len(x), len(x))
                    bx, by = pd.Series(x[i]).rank().values, pd.Series(y[i]).rank().values
                    boots.append(np.corrcoef(bx, by)[0, 1] if bx.std() and by.std() else np.nan)
                high = x > 0.5
                rows.append(dict(model=m, parrot=q, period=P, len_frac=lf, n=len(x), spearman=rho,
                                 ci_lo=np.nanquantile(boots, 0.025), ci_hi=np.nanquantile(boots, 0.975),
                                 n_high=int(high.sum()),
                                 share_parrot_high=(y[high] > 0.5).mean() if high.any() else np.nan,
                                 base_parrot_high=(y > 0.5).mean()))
    return pd.DataFrame(rows)

# Models of grid2.csv run outside .venv, each in its own file: file -> model (2 models:
# chronos_t5_small, moirai_2_small; Moirai only runs in .venv-moirai)
GRID2_EXTRA = {res_path("grid2_t5.csv"): "chronos_t5_small",
               res_path("grid2_moirai.csv"): "moirai_2_small"}
GRID2_CFG = ["period", "kind", "L", "len_frac", "offset", "amp", "k"]   # columns of one configuration


def concat_grid2(base, extra=None):
    """grid2.csv with the models of GRID2_EXTRA added (idempotent).

    base: grid2.csv as a DataFrame; its rows for the GRID2_EXTRA models are dropped first,
    so calling it again on the result gives the same table. extra: {model: DataFrame}
    (default: read the GRID2_EXTRA files); only that model's rows are taken from each file.
    Row order: configurations in their order in base; inside one, the base models, then the
    extra models in GRID2_EXTRA order (series order kept)."""
    import pandas as pd
    if extra is None:
        extra = {m: pd.read_csv(f) for f, m in GRID2_EXTRA.items()}
    keep = base[~base["model"].isin(extra)]
    parts = [keep] + [df[df["model"] == m][base.columns] for m, df in extra.items()]
    out = pd.concat(parts, ignore_index=True)
    # configuration index = order of first appearance in base; stable sort keeps the rest
    cfg = keep[GRID2_CFG].drop_duplicates().reset_index(drop=True)
    cfg["_cfg"] = range(len(cfg))
    out = out.merge(cfg, on=GRID2_CFG, how="left", validate="many_to_one")
    if out["_cfg"].isna().any():
        raise ValueError("concat_grid2: extra rows with a configuration not in base")
    return out.sort_values("_cfg", kind="stable").drop(columns="_cfg").reset_index(drop=True)


def seed_runs(forecast, name, seeds=(0, 1, 2), periods=(24, 48), fracs=(0.5, 1.0), amp=5, k=1, n_series=100):
    """grid2 rows of a sampling model (Chronos T5) under several sampling seeds.

    forecast(batch, h, seed=s): the model; same series and anomalies as --grid2, only
    burst lengths `fracs` (2: P/2, P), one amplitude and one k. Seed 0 is the seed of
    grid2.csv. Rows: seed, model, period, len_frac, series, echo."""
    rows = []
    for s in seeds:
        f = lambda batch, h, s=s: forecast(batch, h, seed=s)
        for P in periods:
            cfg = proportional_configs(P, [("burst", fr) for fr in fracs])
            for r in run({name: f}, period=P, configs=cfg, amps=(amp,), ks=(k,), n_series=n_series):
                rows.append(dict(seed=s, model=name, period=P, len_frac=r["len_frac"],
                                 series=r["series"], echo=r["echo"]))
    return rows


def seed_spread(df):
    """How much the echo moves with the sampling seed (definitions fixed before the run).

    mean_halfrange = per (period, len_frac): (max − min) / 2 of the mean echo over the
    series across seeds; the largest of the configurations ("±x" on the mean).
    series_sd = per (period, len_frac, series): SD across seeds (ddof = 1); its mean over
    all series and configurations ("~x" on a single series).
    Returns (dict with both numbers, table per configuration)."""
    import pandas as pd
    keys = ["period", "len_frac"]
    means = df.groupby(keys + ["seed"])["echo"].mean().unstack("seed")
    sd = df.groupby(keys + ["series"])["echo"].std(ddof=1)
    tab = pd.DataFrame({"mean_halfrange": (means.max(axis=1) - means.min(axis=1)) / 2,
                        "series_sd_mean": sd.groupby(keys).mean(),
                        "series_sd_median": sd.groupby(keys).median()}).reset_index()
    return dict(mean_halfrange=float(tab["mean_halfrange"].max()), series_sd=float(sd.mean())), tab
