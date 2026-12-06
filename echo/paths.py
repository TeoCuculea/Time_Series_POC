"""Where results and figures live: the only place that maps them to folders.

res_path("h4_summary.csv") -> results/h4/h4_summary.csv (the folder comes from the file name,
RESULT_FILES, first match); fig_path("h4", "h4_echo_m.png") -> figures/h4/h4_echo_m.png.
Glob patterns work too: res_path("h4*.csv") -> results/h4/h4*.csv."""

import re

# 8 subfolders of results/ (mirroring figures/, + legacy/)
RESULT_DIRS = {
    "grid": "results/grid",                  # grid2*, summary2_ci, grid2_exceed, parrot_agreement, t5_seed_variability
    "persistence": "results/persistence",    # persist_*, explore_t5_samples*
    "plausibility": "results/plausibility",  # plausibility*, plaus_position_r2*
    "h3": "results/h3",                      # h3*, mask_cost*
    "h4": "results/h4",                      # h4*, explore_h4_interp*
    "explain": "results/explain",            # explain*.npz
    "real": "results/real",                  # real_* (real-data pilot)
    "legacy": "results/legacy",              # grid.csv, summary_ci.csv (--grid, --main; not used by the docx)
}

# File name (without folder; {...} placeholders are ignored) -> folder key, first match wins
RESULT_FILES = (
    ("legacy", r"(grid|summary_ci)\.csv"),
    ("grid", r"grid2.*|summary2_ci.*|parrot_agreement.*|t5_seed_variability.*"),
    ("persistence", r"persist_.*|explore_t5_samples.*"),
    ("plausibility", r"plausibility.*|plaus_position_r2.*"),
    ("h3", r"h3.*|mask_cost.*"),
    ("h4", r"h4.*|explore_h4_interp.*"),
    ("explain", r"explain.*\.npz"),
    ("real", r"real_.*"),
)

# 8 subfolders of figures/
FIG_DIRS = {
    "grid": "figures/grid",                  # main_*, bylen_*, exceed_echo
    "persistence": "figures/persistence",    # persist_dh*
    "plausibility": "figures/plausibility",  # plaus_*
    "examples": "figures/examples",          # one_* (--plot)
    "explain": "figures/explain",            # explain_* (--explain)
    "h3": "figures/h3",
    "h4": "figures/h4",
    "real": "figures/real",                  # real_* (real-data pilot)
}


def result_dir(name):
    """Folder key of a results file name (e.g. "h3_moirai.csv" -> "h3"); KeyError if none."""
    bare = re.sub(r"\{[^}]*\}", "", name)
    for key, rx in RESULT_FILES:
        if re.fullmatch(rx, bare):
            return key
    raise KeyError(f"no results folder for {name!r} (echo/paths.py, RESULT_FILES)")


def res_path(name):
    """Path of a results file: res_path("h4.csv") -> results/h4/h4.csv."""
    return f"{RESULT_DIRS[result_dir(name)]}/{name}"


def fig_path(kind, name):
    """Path of a figure: fig_path("grid", "main_echo_k1.png") -> figures/grid/main_echo_k1.png."""
    return f"{FIG_DIRS[kind]}/{name}"
