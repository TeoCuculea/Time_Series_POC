"""Command line: python echo_poc.py --grid2 --tsfm ... (see README.md)."""

import numpy as np

from .data import proportional_configs
from .baselines import batchify, context_parrot, seasonal_mean, seasonal_median, seasonal_naive
from .models import CHRONOS_MODELS, TSFM_MODELS, make_chronos
from .grid import add_exceedance, run, summarize
from .persistence import patch_test, persistence_test
from .masking import h3_summary, h3_test, mask_cost_test
from .plausibility import plausibility_summary, plausibility_test
from .plots import plot_by_length, plot_exceed, plot_main, plot_one, plot_persistence, plot_plausibility


def arg(name, default=None):
    """The value after `name` on the command line (e.g. --seed 3), otherwise default.

    If the option is present but has no value (e.g. `--chronos` alone), returns ""."""
    import sys
    if name not in sys.argv:
        return default
    i = sys.argv.index(name)
    nxt = sys.argv[i + 1] if i + 1 < len(sys.argv) else ""
    return "" if nxt.startswith("--") else nxt


def main():
    # Examples:
    #   python echo_poc.py                          baselines only
    #   python echo_poc.py --chronos                + all Chronos models
    #   python echo_poc.py --chronos small,c2       + only the chosen ones
    #   python echo_poc.py --plot --chronos small --kind burst --amp 3 --seed 3
    #   python echo_poc.py --grid --chronos         grid P=24 and 48 -> results/grid.csv
    #   python echo_poc.py --main                   main figure from results/grid.csv
    #   python echo_poc.py --grid2 --chronos --n 100  proportional anomalies + uncertainty
    #   python echo_poc.py --grid2 --tsfm --n 100     same, with all 5 TSFMs
    #   python echo_poc.py --plot --chronos c2 --only chronos_2 --period 48 --kind burst --len 0.5
    import sys

    if "--main" in sys.argv:
        # needs no models: only reads the CSV produced by --grid
        import os
        import pandas as pd
        csv = arg("--csv") or "results/grid.csv"
        tabs = []
        for k in (1, 2):
            path, tab = plot_main(csv, k=k)
            tabs.append(tab)
            print(f"saved: {path}")
        tab = pd.concat(tabs)
        os.makedirs("results", exist_ok=True)
        tab.to_csv("results/summary_ci.csv", index=False)
        print("table with means and CIs: results/summary_ci.csv")
        sys.exit(0)

    if "--main2" in sys.argv:
        # figures for the proportional grid (results/grid2.csv), no GPU
        import os
        import pandas as pd
        csv = arg("--csv") or "results/grid2.csv"
        tabs = []
        for metric in ("echo", "echo_q90", "width_in", "width_abs_in"):
            for k in (1, 2):
                path, tab = plot_by_length(csv, k=k, metric=metric)
                tabs.append(tab)
                print(f"saved: {path}")
        os.makedirs("results", exist_ok=True)
        pd.concat(tabs).to_csv("results/summary2_ci.csv", index=False)
        print("table with means and CIs: results/summary2_ci.csv")
        sys.exit(0)

    if "--exceed" in sys.argv:
        # Plausibility step A: interval exceedance, no model runs
        import pandas as pd
        df = add_exceedance(pd.read_csv(arg("--csv") or "results/grid2.csv"))
        df.to_csv("results/grid2_exceed.csv", index=False)
        print("saved: results/grid2_exceed.csv")
        print("saved:", plot_exceed(df))
        sys.exit(0)

    def baselines(P):
        """The baselines depend on the period, so we rebuild them for every P."""
        return {
            "seasonal_naive": batchify(seasonal_naive, P),
            "seasonal_mean": batchify(seasonal_mean, P),
            "seasonal_median": batchify(seasonal_median, P),
            "context_parrot": lambda batch, h: np.array([context_parrot(c, h) for c in batch]),
        }

    # The Chronos models do not depend on the period: we load them only once
    tsfm = {}
    chosen = arg("--chronos")
    if chosen is not None:
        keys = chosen.split(",") if chosen else list(CHRONOS_MODELS)
        for key in keys:
            name, model_id = CHRONOS_MODELS[key]
            tsfm[name] = make_chronos(model_id)
    # --tsfm = the 5 base models; --tsfm t5 or --tsfm moirai = only the chosen ones
    # (moirai only with the interpreter from .venv-moirai)
    chosen = arg("--tsfm")
    if chosen is not None:
        default = ["small", "base", "c2", "timesfm", "tirex"]
        for key in (chosen.split(",") if chosen else default):
            name, loader = TSFM_MODELS[key]
            if name not in tsfm:
                tsfm[name] = loader()

    if "--grid" in sys.argv:
        import os
        import pandas as pd
        rows = []
        for P in (24, 48):
            rows += run({**baselines(P), **tsfm}, period=P)
            print(f"P={P}: done")
        os.makedirs("results", exist_ok=True)
        out = arg("--out") or "results/grid.csv"
        pd.DataFrame(rows).to_csv(out, index=False)   # one row per series
        print(f"{len(rows)} rows saved to {out}\n")
        print(summarize(rows).to_string())
        sys.exit(0)

    if "--grid2" in sys.argv:
        # Anomalies proportional to the period: bursts of P/4, P/2, P and a level of P.
        # Also saves the echo on q0.9 + the interval width (TSFMs only).
        import os
        import pandas as pd
        n = int(arg("--n", 100))
        kinds_fracs = [("burst", 0.25), ("burst", 0.5), ("burst", 1.0), ("level", 1.0)]
        rows = []
        for P in (24, 48):
            cfg = proportional_configs(P, kinds_fracs)
            print(f"P={P}: (kind, L, offset) = {cfg}")
            rows += run({**baselines(P), **tsfm}, period=P, configs=cfg, n_series=n)
        os.makedirs("results", exist_ok=True)
        out = arg("--out") or "results/grid2.csv"
        pd.DataFrame(rows).to_csv(out, index=False)
        print(f"{len(rows)} rows saved to {out}\n")
        print(summarize(rows).to_string())
        sys.exit(0)

    if "--persist" in sys.argv:
        # the control tests (persistence, patch boundaries), TSFMs only
        import os
        import pandas as pd
        n = int(arg("--n", 100))
        s_rows, curves = persistence_test(tsfm, n_series=n)
        s_rows += patch_test(tsfm, n_series=n)
        os.makedirs("results", exist_ok=True)
        pd.DataFrame(s_rows).to_csv("results/persist_series.csv", index=False)
        pd.DataFrame(curves).to_csv("results/persist_curves.csv", index=False)
        print("saved: results/persist_series.csv, results/persist_curves.csv")
        print("saved:", plot_persistence(curves))
        sys.exit(0)

    if "--h3" in sys.argv:
        # H3: masking / interpolation / seasonal imputation of the anomaly (TSFMs only)
        import os
        import pandas as pd
        n = int(arg("--n", 100))
        df = pd.DataFrame(h3_test(tsfm, n_series=n))
        os.makedirs("results", exist_ok=True)
        df.to_csv("results/h3.csv", index=False)
        summ = h3_summary(df)
        summ.to_csv("results/h3_summary.csv", index=False)
        print("saved: results/h3.csv, results/h3_summary.csv")
        sys.exit(0)

    if "--plaus" in sys.argv:
        # Plausibility step B: position in the cycle × within/beyond range × direction
        import os
        import pandas as pd
        df = pd.DataFrame(plausibility_test(tsfm, n_series=int(arg("--n", 100))))
        os.makedirs("results", exist_ok=True)
        df.to_csv("results/plausibility.csv", index=False)
        summ, excl = plausibility_summary(df)
        summ.to_csv("results/plausibility_summary.csv", index=False)
        excl.to_csv("results/plausibility_excluded.csv", index=False)
        print("saved: results/plausibility*.csv")
        print("saved:", *plot_plausibility(df))
        sys.exit(0)

    if "--maskcost" in sys.argv:
        # cost of a false alarm: NaN mask on a normal segment
        import os
        import pandas as pd
        df = pd.DataFrame(mask_cost_test(tsfm, n_series=int(arg("--n", 100))))
        os.makedirs("results", exist_ok=True)
        df.to_csv("results/mask_cost.csv", index=False)
        print("saved: results/mask_cost.csv")
        sys.exit(0)

    P = int(arg("--period", 24))
    forecasters = {**baselines(P), **tsfm}
    if "--plot" in sys.argv:
        # one figure per model, at k=1 and k=2, then stop
        seed = int(arg("--seed", 0))
        kind = arg("--kind", "spike")
        amp = float(arg("--amp", 5))
        amp = int(amp) if amp.is_integer() else amp   # "amp3" in the file name, not "amp3.0"
        # --len 0.5 = anomaly of P/2, with a proportional offset as in --grid2;
        # without --len, the old fixed values remain (6 steps, offset 5)
        L, off = 6, 5
        if arg("--len"):
            _, L, off = proportional_configs(P, [(kind, float(arg("--len")))])[0]
        only = arg("--only")    # e.g. --only chronos_2: only the chosen models
        for name, f in forecasters.items():
            if only and name not in only.split(","):
                continue
            for k in (1, 2):
                path, r_in, r_abs, r_out = plot_one(f, name, period=P, kind=kind,
                                                    amp=amp, k=k, seed=seed,
                                                    burst_len=L, offset=off)
                print(f"{path}: echo={r_in:.3f}, echo_abs={r_abs:.3f}, control={r_out:.3f}")
        sys.exit(0)
    rows = run(forecasters, period=P)
    print(summarize(rows).to_string())
