"""B1 (exploratory, branch explore-b1-false-alarm): the cost of a false alarm on real data.

Design: docs/B1_design.md. Run from the repo root, after python scripts/fetch_smard.py:
    python scripts/b1_false_alarm.py                     # the 2 baselines only = the gate, CPU
    python scripts/b1_false_alarm.py --tsfm KEYS         # + these TSFMs (keys of echo/models.py, comma-separated)
    python scripts/b1_false_alarm.py --report            # summary, gate and figure from all the rows
From .venv-moirai (--tsfm moirai) only the raw rows are written (results/real/b1_false_alarm/)."""

import argparse
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def main(argv=None):
    """--tsfm: model keys (none: baselines only); --report: no models run, only the report."""
    import pandas as pd
    from echo.b1 import B1_BASELINES, B1_SRC, b1_report, b1_rows, b1_windows
    from echo.cli import TSFM_MODELS, raw_only
    from echo.paths import write_results
    from echo.recurrence import h4_baselines
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tsfm", default=None, help="comma-separated model keys, e.g. bolt_small,t5 or moirai")
    ap.add_argument("--report", action="store_true", help="only the report from the saved rows")
    a = ap.parse_args(argv)
    os.chdir(ROOT)
    if not a.report:
        win, ctx, truth = b1_windows()
        models = {} if raw_only() else {b: h4_baselines(24)[b] for b in B1_BASELINES}
        for key in (a.tsfm.split(",") if a.tsfm else []):
            name, loader = TSFM_MODELS[key]
            models[name] = loader()
        rows = []
        for name, f in models.items():
            t0 = time.perf_counter()
            rows += b1_rows({name: f}, win, ctx, truth)
            print(f"{name}: {time.perf_counter() - t0:.1f} s (4 calls of {len(ctx)} windows)")
        df = pd.DataFrame(rows)
        print("saved:", *write_results(df, B1_SRC, baselines=not raw_only()), f"({len(df)} rows)")
        if raw_only():
            return 0
    b1_report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
