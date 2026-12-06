"""One-off migration (6 Dec 2026, reorganization step 3b c): the per-series CSVs -> one CSV per model.

results/h4/h4.csv + results/h4/h4_moirai.csv -> results/h4/h4/baselines.csv + results/h4/h4/<model>.csv, and
the same for the 10 experiments of MODEL_DIRS (echo/paths.py). Text level: every row is copied as it is
(no number is parsed or rewritten), the rows of each model in their old order, the header of the old file.
The baseline rows of grid2_t5.csv / grid2_moirai.csv must equal those of grid2.csv (as concat-grid2
checked), and are then dropped. Checks before writing: every model in one file only, every model in the
registry, the new files hold exactly the old rows. The old files are removed with git rm afterwards (they
stay in git history, commit eab7fe3).

usage: python scripts/migrate_one_csv_per_model.py [--write]   (from the repo root; without --write: the plan)
"""

import csv
import os
import sys

sys.path.insert(0, os.getcwd())
from echo.models import BASELINE_NAMES, MODELS  # noqa: E402
from echo.paths import BASELINES_FILE, MODEL_DIRS, res_path  # noqa: E402

# experiment -> old files (the first one holds the baselines, if any)
OLD = {
    "grid2": ["grid2.csv", "grid2_t5.csv", "grid2_moirai.csv"],
    "h3": ["h3.csv", "h3_t5.csv", "h3_moirai.csv"],
    "mask_cost": ["mask_cost.csv", "mask_cost_t5.csv", "mask_cost_moirai.csv"],
    "h4": ["h4.csv", "h4_moirai.csv"],
    "explore_h4_interp": ["explore_h4_interp.csv"],
    "persist_series": ["persist_series.csv", "persist_series_t5.csv", "persist_series_moirai.csv"],
    "persist_curves": ["persist_curves.csv", "persist_curves_t5.csv", "persist_curves_moirai.csv"],
    "plausibility": ["plausibility.csv"],
    "real_A": ["real_A.csv", "real_A_moirai.csv"],
    "real_B": ["real_B.csv", "real_B_moirai.csv"],
}
NAMES = [m.name for m in MODELS]


def read_lines(path):
    """(header, [(model, line)], newline) of a CSV, lines kept as text (without their line ending)."""
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(nl)
    assert lines[-1] == "", f"{path}: no final line ending"
    header, rows = lines[0], lines[1:-1]
    col = next(csv.reader([header])).index("model")
    return header, [(next(csv.reader([r]))[col], r) for r in rows], nl


def plan(exp):
    """{new file: (header, lines, newline)} for one experiment, after the checks."""
    files = [res_path(f) for f in OLD[exp]]
    header, base_rows, nl = None, None, None
    models, dup = {}, {}
    for i, f in enumerate(files):
        h, rows, n = read_lines(f)
        header, nl = header or h, nl or n
        assert h == header, f"{f}: header differs from {files[0]}"
        base = [r for m, r in rows if m in BASELINE_NAMES]
        if i == 0:
            base_rows = base
        else:
            assert not base or base == base_rows, f"{f}: its baseline rows differ from {files[0]}"
        for m in dict.fromkeys(m for m, _ in rows if m not in BASELINE_NAMES):
            assert m in NAMES, f"{f}: {m} is not a model of the registry"
            mine = [r for mm, r in rows if mm == m]
            if m in models:            # grid2.csv already holds the T5 / Moirai rows (concat-grid2): same text
                assert models[m][1] == mine, f"{m}: its rows in {models[m][0]} and in {f} differ"
                dup[m] = dup.get(m, 0) + len(mine)
                continue
            models[m] = (f, mine)
    out = {}
    folder = MODEL_DIRS[exp]
    if base_rows:
        out[f"{folder}/{BASELINES_FILE}"] = (header, base_rows, nl)
    for m in NAMES:
        if m in models:
            out[f"{folder}/{m}.csv"] = (header, models[m][1], nl)
    # the new files hold exactly the old rows: the baselines once, every model's rows once, in their order
    old = [r for f in files for _, r in read_lines(f)[1]]
    new = [r for _, rows, _ in out.values() for r in rows]
    extra_base = sum(len([1 for m, _ in read_lines(f)[1] if m in BASELINE_NAMES]) for f in files[1:])
    assert len(new) == len(old) - extra_base - sum(dup.values())      # only the repeated copies dropped
    assert set(new) == set(old)                                         # every old row kept, nothing added
    return out, files, dup


def main(write):
    total_old = total_new = 0
    for exp in OLD:
        out, files, dup = plan(exp)
        total_old += len(files)
        total_new += len(out)
        print(f"{exp}: {', '.join(os.path.basename(f) for f in files)} -> {MODEL_DIRS[exp]}/"
              + (f"  (in two files, same text, kept once: {dup})" if dup else ""))
        for path, (_, rows, _) in out.items():
            print(f"    {os.path.basename(path):24s} {len(rows):6d} rows")
        if write:
            os.makedirs(MODEL_DIRS[exp], exist_ok=True)
            for path, (header, rows, nl) in out.items():
                assert not os.path.exists(path), f"{path} exists already"
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(nl.join([header, *rows]) + nl)
    print(f"{total_old} old files -> {total_new} new files" + ("" if write else " (plan only; --write to write)"))


if __name__ == "__main__":
    main("--write" in sys.argv)
