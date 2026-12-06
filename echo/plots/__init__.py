"""All figures, one module per experiment (until 6 Dec 2026 one file, echo/plots.py). Colours come from the
validated palette (see the dataviz skill).

common: save_fig, colours, model styles; examples: plot (one series); grid: main2, exceed; persistence:
persist, t5-samples; plausibility: plaus; h3; h4; explain; real: real-a, real-b.
`from echo.plots import plot_h4` keeps working: every name of the old module is re-exported here."""

import numpy as np

from ..data import inject, layout, make_series, make_twins, proportional_configs
from ..metrics import echo_ratio, mean_ci_table, split_q
from ..models import MODELS, NAN_RULE, Forecaster
from ..paths import FIG_DIRS, fig_path, res_path
from ..plausibility import AMP_BINS, position_r2, upward_rows
from .common import C_ANOM, C_CLEAN, C_GRID, C_INK, C_MUTED, H1_THRESHOLD, TSFM_STYLE, save_fig
from .examples import plot_one
from .grid import plot_by_length, plot_exceed
from .persistence import plot_persistence, plot_t5_samples
from .plausibility import POS_RAMP, plot_dose_abs, plot_plausibility
from .h3 import H3_NOT_NATIVE, H3_STYLE, plot_h3
from .h4 import plot_h4
from .explain import (explain_forecasts, explain_setup, load_explain, plot_explain_echo, plot_explain_gap,
                      typical_seed, typical_seed_gap)
from .real import REAL_A_ORDER, REAL_B_ORDER, plot_real_B, plot_real_vs_synth

# The public names of the old echo/plots.py (49), for `from echo.plots import *` and `from echo import *`;
# without this list `import *` would also take the submodules (grid, real, ...) and hide echo.grid, echo.real
__all__ = [
    "AMP_BINS", "C_ANOM", "C_CLEAN", "C_GRID", "C_INK", "C_MUTED", "FIG_DIRS", "Forecaster", "H1_THRESHOLD",
    "H3_NOT_NATIVE", "H3_STYLE", "MODELS", "NAN_RULE", "POS_RAMP", "REAL_A_ORDER", "REAL_B_ORDER", "TSFM_STYLE",
    "echo_ratio", "explain_forecasts", "explain_setup", "fig_path", "inject", "layout", "load_explain",
    "make_series", "make_twins", "mean_ci_table", "np", "plot_by_length", "plot_dose_abs", "plot_exceed",
    "plot_explain_echo", "plot_explain_gap", "plot_h3", "plot_h4", "plot_one", "plot_persistence",
    "plot_plausibility", "plot_real_B", "plot_real_vs_synth", "plot_t5_samples", "position_r2",
    "proportional_configs", "res_path", "save_fig", "split_q", "typical_seed", "typical_seed_gap", "upward_rows",
]
