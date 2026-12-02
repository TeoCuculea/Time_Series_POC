"""Rename the Romanian labels and column names in results/*.csv to English (no rerun).

    python scripts/migrate_names_en.py              # migrate results/*.csv in place
    python scripts/migrate_names_en.py --check REV  # compare with the files at git revision REV

Only the header and the cells of the listed string columns change; every other cell
is copied as text, so the numbers stay byte-for-byte the same. Running it twice
changes nothing (only the old names are replaced)."""

import argparse
import glob
import io
import subprocess
import sys

# values, per column
VALUES = {
    "variant": {"anomalie": "untreated", "masca": "nan_mask", "sezonier": "seasonal",
                "masca_centru50": "nan_mask_center50", "sezonier_med3": "seasonal_med3"},
    "test": {"distanta": "distance"},
    "label": {"vale": "trough", "pantă": "slope", "vârf": "peak"},
}

# column names
COLUMNS = {
    "reducere": "reduction",
    "mae_masca": "mae_nan_mask", "width_masca": "width_nan_mask",
    "mae_sezonier": "mae_seasonal", "width_sezonier": "width_seasonal",
    "up_excluse": "up_excluded", "drop_excluse": "drop_excluded",
    "r2_amp_poz": "r2_amp_pos",
}


def migrate_text(text):
    """Return (new text, number of changed cells) for one CSV file's content."""
    lines = text.splitlines(keepends=True)
    if not lines:
        return text, 0

    def split(line):
        body = line.rstrip("\r\n")
        assert '"' not in body, "quoted CSV fields are not supported"
        return body.split(","), line[len(body):]

    head, end = split(lines[0])
    changed = sum(c in COLUMNS for c in head)
    cols = {i: VALUES[c] for i, c in enumerate(head) if c in VALUES}
    out = [",".join(COLUMNS.get(c, c) for c in head) + end]
    for line in lines[1:]:
        if not cols:
            out.append(line)
            continue
        cells, end = split(line)
        for i, mapping in cols.items():
            if cells[i] in mapping:
                cells[i] = mapping[cells[i]]
                changed += 1
        out.append(",".join(cells) + end)
    return "".join(out), changed


def check(path, rev):
    """The file now == the file at `rev` with the names mapped: same rows, numbers exactly equal."""
    import pandas as pd
    old_text = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True,
                              check=True).stdout.decode("utf-8")
    old = pd.read_csv(io.StringIO(old_text)).rename(columns=COLUMNS)
    for col, mapping in VALUES.items():
        if col in old:
            old[col] = old[col].replace(mapping)
    new = pd.read_csv(path)
    pd.testing.assert_frame_equal(new, old, check_exact=True)
    return len(new)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("files", nargs="*", help="CSV files (default: results/*.csv)")
    p.add_argument("--check", metavar="REV", help="compare with the files at this git revision")
    a = p.parse_args(argv)
    files = a.files or sorted(glob.glob("results/*.csv"))
    for f in files:
        f = f.replace("\\", "/")
        if a.check:
            print(f"{f}: {check(f, a.check)} rows, identical after renaming")
            continue
        with open(f, encoding="utf-8", newline="") as fh:
            text = fh.read()
        new, n = migrate_text(text)
        if new != text:
            with open(f, "w", encoding="utf-8", newline="") as fh:
                fh.write(new)
        print(f"{f}: {n} cells / columns renamed")


if __name__ == "__main__":
    sys.exit(main())
