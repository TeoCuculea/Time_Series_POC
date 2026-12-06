"""Plausibility with more models (written before step 4: Chronos T5 and Moirai): the pre-registered rule and
the 5.6 sentences use the 5 models listed in RULE_MODELS (echo/plausibility.py); a model added to the folder
gets rows of its own and changes nothing for those 5 (summary, excluded series, ΔR² of position).

Run from the repo root:  python -m pytest -q
"""

import os

import numpy as np
import pandas as pd

from echo.paths import read_results
from echo.plausibility import RULE_MODELS, plausibility_summary, position_r2, rule_rows, upward_rows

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
