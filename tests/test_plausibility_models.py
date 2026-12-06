"""Plausibility with more models (written before step 4: Chronos T5 and Moirai): the pre-registered rule and
the 5.6 sentences use the 5 models listed in RULE_MODELS (echo/plausibility.py); a model added to the folder
gets rows of its own and changes nothing for those 5 (summary, excluded series, ΔR² of position, the rule).
The decision rule (docs/PLAUS_design.md, plausibility_rule): conditions, both readings, unit = the model.

Run from the repo root:  python -m pytest -q
"""

import os

import numpy as np
import pandas as pd

from echo.paths import read_results
from echo.plausibility import (RULE_MODELS, plausibility_rule, plausibility_summary, position_r2, rule_rows,
                               upward_rows)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_rule_models_are_the_five_base_models():
    from echo.models import BY_KEY, DEFAULT_KEYS
    assert RULE_MODELS == tuple(BY_KEY[k].name for k in DEFAULT_KEYS)


def test_an_added_model_changes_nothing_for_the_five(register_model):
    """The 5 models at P = 24 (results/plausibility/plausibility/) with and without a 6th model (TiRex's rows,
    echo shifted, under another name): the rows of the 5 are identical."""
    register_model("extra_model")
    five = read_results("plausibility", root=ROOT)
    five = five[five.period == 24].reset_index(drop=True)
    extra = five[five.model == "tirex"].assign(model="extra_model", echo=lambda d: d.echo * 0.5 + 0.1)
    six = pd.concat([five, extra], ignore_index=True)
    s5, x5 = plausibility_summary(five)
    s6, x6 = plausibility_summary(six)
    assert set(s6.model) == set(RULE_MODELS) | {"extra_model"}
    pd.testing.assert_frame_equal(rule_rows(s6).reset_index(drop=True), s5.reset_index(drop=True))
    pd.testing.assert_frame_equal(x6, x5)
    r5, r6 = position_r2(upward_rows(five)), position_r2(upward_rows(six))
    pd.testing.assert_frame_equal(rule_rows(r6).reset_index(drop=True), r5.reset_index(drop=True))
    assert np.array_equal(rule_rows(r6)["delta_r2"].values, r5["delta_r2"].values)


# ---------------------------------------------------------------- the decision rule (docs/PLAUS_design.md)
def summary_of(model, values, labels=("trough", "slope"), periods=(24, 48)):
    """Summary rows of one model: values = {contrast: (mean, ci_lo)}, the same in every cell."""
    return pd.DataFrame([dict(model=model, period=P, label=lab, contrast=c, n=50, mean=mean, ci_lo=lo, ci_hi=lo + 1)
                         for P in periods for lab in labels for c, (mean, lo) in values.items()])


PASS = dict(in_out_echo=(0.2, 0.1), in_out_shift=(0.05, 0.01), kink=(0.03, 0.01))


def flags(rule, model):
    return rule[(rule.level == "model") & (rule.model == model)].iloc[0]


def test_rule_conditions_and_readings():
    """Condition 1 always with CI; conditions 2 and 3 on the mean or with CI; the model needs its 4 cells."""
    summ = pd.concat([summary_of("tirex", PASS),
                      summary_of("timesfm_2p5", {**PASS, "in_out_shift": (0.0, -0.01)}),   # mean ≥ 0 only
                      summary_of("chronos_2", {**PASS, "kink": (0.01, -0.01)}),            # mean > 0 only
                      summary_of("chronos_bolt_base", {**PASS, "in_out_echo": (0.2, -0.01)})])
    rule = plausibility_rule(summ)
    assert flags(rule, "tirex")[["met_mean", "met_ci"]].tolist() == [True, True]
    assert flags(rule, "timesfm_2p5")[["met_mean", "met_ci"]].tolist() == [True, False]
    assert flags(rule, "chronos_2")[["met_mean", "met_ci"]].tolist() == [True, False]
    assert flags(rule, "chronos_bolt_base")[["met_mean", "met_ci"]].tolist() == [False, False]
    assert flags(rule, "chronos_bolt_small")[["met_mean", "met_ci"]].tolist() == [False, False]   # no rows
    ext = rule[rule.level == "extension"].iloc[0]
    assert ext.met_mean and ext.met_ci
    one_cell = summ[~((summ.model == "tirex") & (summ.period == 48) & (summ.label == "trough") & (summ.contrast == "kink"))]
    r = plausibility_rule(one_cell)
    assert not flags(r, "tirex").met_ci                       # 3 of its 4 cells: not met
    assert r[(r.level == "cell") & (r.model == "tirex")].met_ci.sum() == 3
    ext2 = plausibility_rule(summ[summ.model != "tirex"]).query("level == 'extension'").iloc[0]
    assert ext2.met_mean and not ext2.met_ci                 # TimesFM / Chronos-2 meet it on the mean only


def test_rule_on_the_results():
    """The rule on the committed summary: no model in either reading, the extension clause not met; cells:
    2 of 20 with CI, 3 on the mean (docs/PLAUS_design.md, sections 3 and 4)."""
    summ = pd.read_csv(os.path.join(ROOT, "results", "plausibility", "plausibility_summary.csv"))
    rule = plausibility_rule(summ)
    cells, models = rule[rule.level == "cell"], rule[rule.level == "model"]
    assert len(cells) == 20 and list(models.model) == list(RULE_MODELS)
    assert not models.met_mean.any() and not models.met_ci.any()
    assert not rule[rule.level == "extension"].met_mean.iloc[0] and not rule[rule.level == "extension"].met_ci.iloc[0]
    key = lambda d: {(m, int(P), lab) for m, P, lab in d[["model", "period", "label"]].values}
    assert key(cells[cells.met_ci]) == {("tirex", 48, "slope"), ("timesfm_2p5", 24, "trough")}
    assert key(cells[cells.met_mean]) == {("tirex", 48, "slope"), ("timesfm_2p5", 24, "trough"), ("tirex", 48, "trough")}


def test_rule_ignores_an_added_model():
    summ = pd.read_csv(os.path.join(ROOT, "results", "plausibility", "plausibility_summary.csv"))
    extra = summ[summ.model == "tirex"].assign(model="chronos_t5_small", mean=1.0, ci_lo=1.0)
    pd.testing.assert_frame_equal(plausibility_rule(pd.concat([summ, extra])), plausibility_rule(summ))
