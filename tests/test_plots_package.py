"""The figures package echo/plots/ (step 3b b, 6 Dec 2026: echo/plots.py split by experiment, code moved
verbatim): the old names still import from echo.plots, each figure lives in its experiment's module, and
`from echo import *` does not hide echo.grid / echo.real / ... behind the submodules of the same name.

Run from the repo root:  python -m pytest -q
"""

import importlib

import echo
import echo.plots as plots

# figure function -> module of echo/plots/ (9 modules: common, examples, grid, persistence, plausibility,
# h3, h4, explain, real)
WHERE = {
    "save_fig": "common", "plot_one": "examples", "plot_by_length": "grid", "plot_exceed": "grid",
    "plot_persistence": "persistence", "plot_t5_samples": "persistence", "plot_plausibility": "plausibility",
    "plot_dose_abs": "plausibility", "plot_h3": "h3", "plot_h4": "h4", "typical_seed": "explain",
    "typical_seed_gap": "explain", "explain_setup": "explain", "explain_forecasts": "explain",
    "load_explain": "explain", "plot_explain_echo": "explain", "plot_explain_gap": "explain",
    "plot_real_vs_synth": "real", "plot_real_B": "real",
}


def test_old_names_still_import_from_echo_plots():
    """The 49 public names of the old module, each one importable from echo.plots."""
    assert len(plots.__all__) == len(set(plots.__all__)) == 49
    for name in plots.__all__:
        assert hasattr(plots, name), name


def test_each_figure_lives_in_its_experiment_module():
    for name, mod in WHERE.items():
        fn = getattr(plots, name)
        assert fn.__module__ == f"echo.plots.{mod}", (name, fn.__module__)
        assert getattr(importlib.import_module(f"echo.plots.{mod}"), name) is fn


def test_echo_star_import_keeps_the_experiment_modules():
    """echo.grid, echo.persistence, echo.plausibility, echo.real are the experiment modules, not figures."""
    for mod in ("grid", "persistence", "plausibility", "real"):
        importlib.import_module(f"echo.{mod}")
        assert getattr(echo, mod).__name__ == f"echo.{mod}"
    assert not set(plots.__all__) & {"common", "examples", "grid", "persistence", "plausibility", "h3", "h4",
                                     "explain", "real"}
