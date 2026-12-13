"""Where results and figures live: the only place that maps them to folders.

res_path("h4_summary.csv") -> results/h4/h4_summary.csv (the folder comes from the file name,
RESULT_FILES, first match); fig_path("h4", "h4_echo_m.png") -> figures/h4/h4_echo_m.png.
Glob patterns work too: res_path("h4*.csv") -> results/h4/h4*.csv.

Per-series rows: one CSV per model (since 6 Dec 2026, step 3b c), in a subfolder per experiment
(MODEL_DIRS): results/h4/h4/baselines.csv, results/h4/h4/chronos_bolt_small.csv, ...; read_results reads
a subfolder in a fixed order, write_results writes it."""

import re

# 7 subfolders of results/ (mirroring figures/)
RESULT_DIRS = {
    "grid": "results/grid",                  # grid2*, summary2_ci, grid2_exceed, parrot_agreement, t5_seed_variability
    "persistence": "results/persistence",    # persist_*, explore_t5_samples*
    "plausibility": "results/plausibility",  # plausibility*, plaus_position_r2*, plaus_rule
    "h3": "results/h3",                      # h3*, mask_cost*
    "h4": "results/h4",                      # h4*, explore_h4_interp*
    "explain": "results/explain",            # explain*.npz
    "real": "results/real",                  # real_* (real-data pilot)
}

# File name (without folder; {...} placeholders are ignored) -> folder key, first match wins
RESULT_FILES = (
    ("grid", r"grid2.*|summary2_ci.*|parrot_agreement.*|t5_seed_variability.*"),
    ("persistence", r"persist_.*|explore_t5_samples.*"),
    ("plausibility", r"plausibility.*|plaus_position_r2.*|plaus_rule.*"),
    ("h3", r"h3.*|mask_cost.*"),
    ("h4", r"h4.*|explore_h4_interp.*"),
    ("explain", r"explain.*\.npz"),
    ("real", r"real_.*"),
)

# 9 subfolders of figures/
FIG_DIRS = {
    "grid": "figures/grid",                  # main_*, bylen_*, exceed_echo
    "persistence": "figures/persistence",    # persist_dh*
    "plausibility": "figures/plausibility",  # plaus_*
    "examples": "figures/examples",          # one_* (--plot)
    "explain": "figures/explain",            # explain_* (--explain)
    "h3": "figures/h3",
    "h4": "figures/h4",
    "real": "figures/real",                  # real_* (real-data pilot)
    "demo": "figures/demo",                  # demo_* (demo, for the presentation)
}


def result_dir(name):
    """Folder key of a results file name (e.g. "h3_summary_t5.csv" -> "h3"); KeyError if none."""
    bare = re.sub(r"\{[^}]*\}", "", name)
    for key, rx in RESULT_FILES:
        if re.fullmatch(rx, bare):
            return key
    raise KeyError(f"no results folder for {name!r} (echo/paths.py, RESULT_FILES)")


def res_path(name):
    """Path of a results file: res_path("h4_gate.csv") -> results/h4/h4_gate.csv."""
    return f"{RESULT_DIRS[result_dir(name)]}/{name}"


def fig_path(kind, name):
    """Path of a figure: fig_path("grid", "main_echo_k1.png") -> figures/grid/main_echo_k1.png."""
    return f"{FIG_DIRS[kind]}/{name}"


# ---------------------------------------------------------------- one CSV per model
# 11 experiments whose per-series rows are one CSV per model: name -> subfolder (the old file name)
MODEL_DIRS = {
    "grid2": "results/grid/grid2",
    "h3": "results/h3/h3",
    "mask_cost": "results/h3/mask_cost",
    "h4": "results/h4/h4",
    "explore_h4_interp": "results/h4/explore_h4_interp",
    "persist_series": "results/persistence/persist_series",
    "persist_curves": "results/persistence/persist_curves",
    "plausibility": "results/plausibility/plausibility",
    "real_A": "results/real/real_A",
    "real_B": "results/real/real_B",
    "b1_false_alarm": "results/real/b1_false_alarm",     # B1, exploratory (branch explore-b1-false-alarm)
}
BASELINES_FILE = "baselines.csv"      # the 5 baselines of an experiment, one file
CRLF, LF = chr(13) + chr(10), chr(10)  # line endings: compare texts with LF only


class UnknownResultFile(ValueError):
    """A file in a per-model folder that is neither baselines.csv nor a model of the registry."""


def model_dir(src, root=None):
    """Folder of an experiment: src = a key of MODEL_DIRS or a folder path; root: repo root (None: cwd)."""
    import os
    folder = MODEL_DIRS.get(src, src)
    return os.path.join(root, folder) if root else folder


def model_files(src, models=None, root=None):
    """The CSVs of a per-model folder in the fixed order: baselines.csv, then the models in the order of
    the registry (echo/models.py, MODELS). models: only these model names (None: all); a file that is
    neither baselines.csv nor a model of the registry stops the run (UnknownResultFile)."""
    import os
    from . import models as registry
    folder = model_dir(src, root)
    names = [m.name for m in registry.MODELS]
    found = sorted(f for f in os.listdir(folder) if f.endswith(".csv")) if os.path.isdir(folder) else []
    unknown = [f for f in found if f != BASELINES_FILE and f[:-4] not in names]
    if unknown:
        raise UnknownResultFile(f"{folder}: {', '.join(unknown)} is neither {BASELINES_FILE} nor a model of the "
                                "registry (echo/models.py, MODELS)")
    order = [BASELINES_FILE] + [f"{n}.csv" for n in names]
    keep = lambda f: models is None or (f[:-4] in models if f != BASELINES_FILE else
                                        any(m in registry.BASELINE_NAMES for m in models))
    return [os.path.join(folder, f).replace("\\", "/") for f in order if f in found and keep(f)]


def read_results(src, models=None, root=None):
    """Per-series rows: src = a key of MODEL_DIRS or a folder (its CSVs concatenated in the order of
    model_files), or one CSV file. models: only these model names. None if there is no file."""
    import os
    import pandas as pd
    path = model_dir(src, root)
    if os.path.isfile(path):
        df = pd.read_csv(path)
        return df if models is None else df[df["model"].isin(models)].reset_index(drop=True)
    files = model_files(src, models, root)
    if not files:
        return None
    df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    return df if models is None else df[df["model"].isin(models)].reset_index(drop=True)


def write_results(df, name, baselines=True):
    """Write per-series rows, one CSV per model, into MODEL_DIRS[name] (rows of each model in their order).
    The baseline rows go to baselines.csv (baselines=False: not written, e.g. from .venv-moirai); if
    baselines.csv exists, the new rows must be the same text, else the run stops. Returns the paths."""
    import os
    from .models import BASELINE_NAMES
    folder = MODEL_DIRS[name]
    os.makedirs(folder, exist_ok=True)
    out = []
    names = list(dict.fromkeys(df["model"]))
    base = [m for m in names if m in BASELINE_NAMES]
    if base and baselines:
        path = f"{folder}/{BASELINES_FILE}"
        rows = df[df["model"].isin(base)]
        if os.path.exists(path):
            with open(path, encoding="utf-8", newline="") as f:
                old = f.read().replace(CRLF, LF)
            new = rows.to_csv(index=False)
            if new is not None and new.replace(CRLF, LF) != old:
                raise SystemExit(f"{path}: the baseline rows of this run differ from the saved ones; "
                                 "nothing written (move the old file away to replace it)")
        else:
            rows.to_csv(path, index=False)
        out.append(path)
    for m in names:
        if m not in BASELINE_NAMES:
            path = f"{folder}/{m}.csv"
            df[df["model"] == m].to_csv(path, index=False)
            out.append(path)
    return out
