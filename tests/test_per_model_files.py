"""One CSV per model (step 3b c, 6 Dec 2026; echo/paths.py: MODEL_DIRS, model_files, read_results,
write_results): the fixed read order, an unknown file stops the run, a registered model is read, the
baselines are written once, and (slow) the new files hold exactly the rows of the old files at commit
eab7fe3 (read with git show; skipped if that commit is not in the clone).

Run from the repo root:  python -m pytest -q
"""

import os
import subprocess

import pandas as pd
import pytest

from echo.models import BASELINE_NAMES, MODELS
from echo.paths import MODEL_DIRS, UnknownResultFile, model_files, read_results, write_results

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_COMMIT = "eab7fe3"           # the last commit with the old files (step 3b b)


def rows(model, n=2, P=24):
    return pd.DataFrame(dict(model=model, period=P, series=range(n), echo=[0.5] * n))


def test_read_order_is_fixed(tmp_path):
    """baselines.csv first, then the models in the order of the registry, whatever the file names say."""
    for m in ("tirex", "moirai_2_small", "chronos_bolt_small", "chronos_t5_small"):
        rows(m).to_csv(tmp_path / f"{m}.csv", index=False)
    pd.concat([rows("seasonal_naive"), rows("parrot_fullP")]).to_csv(tmp_path / "baselines.csv", index=False)
    names = [os.path.basename(f) for f in model_files(str(tmp_path))]
    assert names == ["baselines.csv", "chronos_bolt_small.csv", "tirex.csv", "chronos_t5_small.csv",
                     "moirai_2_small.csv"]
    df = read_results(str(tmp_path))
    assert list(dict.fromkeys(df.model)) == ["seasonal_naive", "parrot_fullP", "chronos_bolt_small", "tirex",
                                             "chronos_t5_small", "moirai_2_small"]
    assert set(read_results(str(tmp_path), ["tirex"]).model) == {"tirex"}
    assert read_results(str(tmp_path / "missing")) is None


def test_unknown_file_stops_the_run(tmp_path):
    rows("tirex").to_csv(tmp_path / "tirex.csv", index=False)
    rows("my_model").to_csv(tmp_path / "my_model.csv", index=False)
    with pytest.raises(UnknownResultFile, match="my_model.csv"):
        read_results(str(tmp_path))


def test_registered_model_is_read_after_the_registry(tmp_path, register_model):
    register_model("fake_nan")
    for m in ("fake_nan", "tirex"):
        rows(m).to_csv(tmp_path / f"{m}.csv", index=False)
    assert list(dict.fromkeys(read_results(str(tmp_path)).model)) == ["tirex", "fake_nan"]


def test_write_results_one_file_per_model_and_baselines_once(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    df = pd.concat([rows("seasonal_naive"), rows("tirex"), rows("seasonal_mean"), rows("chronos_2")])
    out = write_results(df, "h4")
    folder = MODEL_DIRS["h4"]
    assert out == [f"{folder}/baselines.csv", f"{folder}/tirex.csv", f"{folder}/chronos_2.csv"]
    assert list(pd.read_csv(out[0]).model.unique()) == ["seasonal_naive", "seasonal_mean"]
    write_results(df, "h4")                                   # same baselines: nothing to stop
    changed = df.assign(echo=df.echo + (df.model == "seasonal_naive"))
    with pytest.raises(SystemExit, match="baseline rows"):
        write_results(changed, "h4")
    write_results(changed, "h4", baselines=False)             # from .venv-moirai: baselines not written
    assert pd.read_csv(out[0]).echo.eq(0.5).all()


# ---------------------------------------------------------------- the migration kept every row (slow)
# experiment -> its old files at OLD_COMMIT (the first one holds the baselines, if any)
OLD = {
    "grid2": ["grid/grid2.csv", "grid/grid2_t5.csv", "grid/grid2_moirai.csv"],
    "h3": ["h3/h3.csv", "h3/h3_t5.csv", "h3/h3_moirai.csv"],
    "mask_cost": ["h3/mask_cost.csv", "h3/mask_cost_t5.csv", "h3/mask_cost_moirai.csv"],
    "h4": ["h4/h4.csv", "h4/h4_moirai.csv"],
    "explore_h4_interp": ["h4/explore_h4_interp.csv"],
    "persist_series": ["persistence/persist_series.csv", "persistence/persist_series_t5.csv",
                       "persistence/persist_series_moirai.csv"],
    "persist_curves": ["persistence/persist_curves.csv", "persistence/persist_curves_t5.csv",
                       "persistence/persist_curves_moirai.csv"],
    "plausibility": ["plausibility/plausibility.csv"],
    "real_A": ["real/real_A.csv", "real/real_A_moirai.csv"],
    "real_B": ["real/real_B.csv", "real/real_B_moirai.csv"],
}


def git_text(path):
    """Text of results/<path> at OLD_COMMIT (LF), or skip if the commit is not in this clone."""
    p = subprocess.run(["git", "show", f"{OLD_COMMIT}:results/{path}"], cwd=ROOT, capture_output=True)
    if p.returncode != 0:
        pytest.skip(f"commit {OLD_COMMIT} (the old files) is not available here, e.g. a clone without "
                    f"history: git fetch --unshallow")
    return p.stdout.decode("utf-8").replace("\r\n", "\n")


def model_of(header, line):
    import csv
    return next(csv.reader([line]))[next(csv.reader([header])).index("model")]


@pytest.mark.slow
@pytest.mark.parametrize("exp", list(OLD))
def test_new_files_hold_the_old_rows(exp):
    """The new files, read in their fixed order, = the rows of the old files grouped by model (baselines once,
    then the registry order), text for text; for grid2, read_grid2 gives back grid2.csv byte for byte. Files of
    models run after the migration (e.g. the plausibility of T5 and Moirai, 9 Dec 2026) are left out."""
    old = [git_text(f).rstrip("\n").split("\n") for f in OLD[exp]]
    header = old[0][0]
    want, seen = [r for r in old[0][1:] if model_of(header, r) in BASELINE_NAMES], set()
    for m in [m.name for m in MODELS]:
        for lines in old:
            mine = [r for r in lines[1:] if model_of(header, r) == m]
            if mine and m not in seen:
                want += mine
                seen.add(m)
    got, old_models = [], {model_of(header, r) for lines in old for r in lines[1:]}
    for f in model_files(exp, models=old_models, root=ROOT):
        lines = open(f, encoding="utf-8").read().rstrip("\n").split("\n")
        assert lines[0] == header, f
        got += lines[1:]
    assert got == want
    if exp == "grid2":
        from echo.grid import read_grid2
        cwd = os.getcwd()
        os.chdir(ROOT)
        try:
            text = read_grid2().to_csv(index=False, lineterminator="\n")
        finally:
            os.chdir(cwd)
        assert text == git_text("grid/grid2.csv")
