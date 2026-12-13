"""B1 (exploratory, branch explore-b1-false-alarm; echo/b1.py, docs/B1_design.md), fast and without GPU.

Run from the repo root:  python -m pytest -q tests/test_b1.py"""

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from echo import b1                                    # noqa: E402
from echo.paths import read_results                    # noqa: E402
from echo.recurrence import h4_baselines               # noqa: E402


def synthetic(n=40, seed=0):
    """n windows of a daily hump + noise: windows table (week = 10 clusters), contexts (n, 192), truth (n, 24)."""
    rng = np.random.default_rng(seed)
    t = np.arange(192 + 24)
    y = 100 + 30 * np.sin(2 * np.pi * (t % 24 - 6) / 24).clip(0) + rng.normal(0, 3, (n, len(t)))
    win = pd.DataFrame(dict(region="X", origin=[f"o{i}" for i in range(n)], weekday="Thursday",
                            week=[f"w{i % 10}" for i in range(n)]))
    return win, y[:, :192], y[:, 192:]


def test_gate_exact_on_synthetic_windows():
    """The 2 baselines through b1_rows equal the numpy forecasts of b1_expected; outside 05-16 unchanged."""
    win, ctx, truth = synthetic()
    b = h4_baselines(24)
    df = pd.DataFrame(b1.b1_rows({m: b[m] for m in b1.B1_BASELINES}, win, ctx, truth))
    gate = b1.b1_gate(df, ctx, truth)
    assert len(gate) == 2 * 4 + 2 and gate.ok.all(), gate


def test_a_sampling_model_gets_the_same_draws_and_costs_zero():
    """A model that ignores the context and draws with a seed reset at every call: the same draws for the
    reference and every remedy (separate calls of the same size), so every cost is 0 with the CI [0; 0]."""
    win, ctx, truth = synthetic()

    def sampler(batch, h):
        rng = np.random.default_rng(0)
        med = rng.normal(100, 10, (len(batch), h))
        return np.stack([med - 5, med, med + 5], axis=-1)

    summ = b1.b1_summary(pd.DataFrame(b1.b1_rows({"fake": sampler}, win, ctx, truth)), n_boot=200)
    cols = [c for m in b1.B1_MEASURES for c in (m, f"{m}_lo", f"{m}_hi")]
    assert len(summ) == 3 and np.allclose(summ[cols].values, 0, atol=1e-12)


def test_cost_table_is_reproduced_from_the_rows():
    """results/real/b1_false_alarm_cost.csv = b1_summary of results/real/b1_false_alarm/ (no models run)."""
    saved = pd.read_csv(os.path.join(ROOT, "results", "real", "b1_false_alarm_cost.csv"))
    again = b1.b1_summary(read_results("b1_false_alarm", root=ROOT))
    assert list(saved.columns) == list(again.columns)
    assert saved[["model", "remedy"]].equals(again[["model", "remedy"]])
    num = saved.select_dtypes("number").columns
    assert np.allclose(saved[num].values, again[num].values, rtol=0, atol=1e-12, equal_nan=True)
