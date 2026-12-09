"""The demo (python echo_poc.py demo, echo/demo.py), fast and without GPU: the baselines stand in for the two
models. Each step must give the echo of the same series in the H4 rows (results/h4/h4/baselines.csv),
3 figures, a pause between steps; the series follows its selection rule on results/h4/h4/.

Run from the repo root:  python -m pytest -q tests/test_demo.py
"""

import os

import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")                     # no window during the tests

import echo.cli as cli                    # noqa: E402
import echo.demo as demo                  # noqa: E402
from echo.paths import read_results       # noqa: E402
from echo.recurrence import h4_baselines  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def stand_ins():
    """Bolt small -> seasonal naive (NaN filled from the previous period), TimesFM -> seasonal mean (nanmean)."""
    b = h4_baselines(demo.DEMO_P)
    return {"seasonal_naive": b["seasonal_naive"], "seasonal_mean": b["seasonal_mean"]}


def test_steps_match_h4_and_theory(tmp_path, capsys):
    ref = read_results(os.path.join(ROOT, "results", "h4", "h4", "baselines.csv"))
    pauses = []
    out = demo.run_demo(stand_ins(), pause=pauses.append, out_dir=str(tmp_path), ref=ref)
    # 4 echoes: steps 1 and 2 with the first model, step 3 with both
    assert [(f, n) for f, n, _ in out] == [
        ("demo_1_one_off", "seasonal_naive"), ("demo_2_nan_mask", "seasonal_naive"),
        ("demo_3_m8_nan_mask", "seasonal_naive"), ("demo_3_m8_nan_mask", "seasonal_mean")]
    st = {s.file: s for s in demo.DEMO_STEPS}
    for f, name, e in out:
        want = demo.h4_value(ref, name, st[f].m, st[f].remedy, demo.DEMO_SEED)
        assert e == pytest.approx(want, abs=1e-9), (f, name)
    # theory (docs/H4_design.md, section 4): naive copies the last period, nan_mask removes it
    assert out[0][2] == pytest.approx(1, abs=1e-9)
    assert abs(out[1][2]) < 0.05 and out[2][2] == pytest.approx(1, abs=0.05)
    assert out[3][2] == pytest.approx(1, abs=0.05)
    assert len(pauses) == 2                                       # between the 3 steps (Agg: no final pause)
    assert sorted(os.listdir(tmp_path)) == [f"{s.file}.png" for s in demo.DEMO_STEPS]
    text = capsys.readouterr().out
    assert text.count("echo = ") == 4 and text.count("H4, same series:") == 4


def test_the_series_follows_its_rule():
    """DEMO_SEED = pick_demo_seed on the H4 rows of Bolt small and TimesFM (results/h4/h4/)."""
    rows = read_results(os.path.join(ROOT, "results", "h4", "h4"), demo.DEMO_MODELS)
    assert demo.pick_demo_seed(rows) == demo.DEMO_SEED == 63


def test_pick_rule_on_a_small_table():
    """Top quartile of the first model's m = 1 echo, then the second model's m = 8 echo closest to its mean."""
    rows = []
    for s, (a, b) in enumerate([(0.9, 0.0), (0.8, 0.5), (0.1, 0.5), (0.2, 0.6), (0.3, 0.4), (0.1, 0.5),
                                (0.2, 0.5), (0.1, 0.5)]):
        rows += [dict(model="A", period=24, m=1, remedy="untreated", series=s, echo=a),
                 dict(model="B", period=24, m=8, remedy="nan_mask", series=s, echo=b)]
    # top quartile of A: series 0, 1; mean of B = 0.4375 -> series 1 (0.5) is closer than series 0 (0.0)
    assert demo.pick_demo_seed(pd.DataFrame(rows), "A", "B") == 1


def test_cli_demo_loads_the_two_models_and_runs(monkeypatch, tmp_path, capsys):
    """python echo_poc.py demo: the 2 models of load_demo_models, the 3 steps, Enter asked twice
    (a closed stdin goes on), figures in figures/demo/ of the working folder."""
    b = stand_ins()
    monkeypatch.setattr(demo, "load_demo_models", lambda: {demo.DEMO_MODELS[0]: b["seasonal_naive"],
                                                           demo.DEMO_MODELS[1]: b["seasonal_mean"]})
    asked = []

    def closed_stdin(prompt):
        asked.append(prompt)
        raise EOFError
    monkeypatch.setattr("builtins.input", closed_stdin)
    monkeypatch.setenv("ECHO_RAW_ONLY", "0")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as e:
        cli.main(["demo"])
    assert e.value.code == 0 and len(asked) == 2
    assert sorted(os.listdir(tmp_path / "figures" / "demo")) == [f"{s.file}.png" for s in demo.DEMO_STEPS]
    assert "series 63" in capsys.readouterr().out
