"""Check the hand-written numbers of docs/make_doc.py against results/*.csv (report only).

    python scripts/check_doc_numbers.py            # exit code 1 if a number differs or is not found

The numbers are read from the make_doc.py source (string constants, via ast), so the check
follows the text as it is now. Checked (all at burst P/2, 5σ, k = 1):
  - H1 table: echo mean and 95% CI per model and P            <- results/summary2_ci.csv
  - H3 table: reduction per variant, model and P              <- results/h3_summary{,_moirai,_t5}.csv
  - H3, Moirai nan_mask echo (P = 24 / 48)                    <- results/h3_summary_moirai.csv
  - false-alarm cost, % MAE increase = mean(mae_<fill>) / mean(mae_full) − 1
                                                              <- results/mask_cost{,_moirai,_t5}.csv
  - ΔR² range (position after amplitude)                      <- results/plaus_position_r2.csv
Tolerance: |doc − csv| > 0.005 is reported; percentages are compared as fractions
(0.005 = 0.5 percentage points), so rounding to the printed digits never counts as a difference."""

import ast
import os
import re
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOL = 0.005

# Labels of make_doc.py -> model names in the CSVs (9 labels: 7 TSFMs, 2 parroting variants)
MODELS = {"Chronos-Bolt small": "chronos_bolt_small", "Chronos-Bolt base": "chronos_bolt_base",
          "Chronos-2": "chronos_2", "TimesFM 2.5": "timesfm_2p5", "TiRex": "tirex",
          "Chronos T5 small": "chronos_t5_small", "Moirai 2.0 small": "moirai_2_small",
          "Moirai 2.0": "moirai_2_small", "context parroting": "context_parrot",
          "context parroting fullP": "parrot_fullP"}
# Columns of the H3 table, in order (4 variants)
H3_VARIANTS = ["nan_mask", "nan_mask_center50", "interp", "seasonal"]


def num(s):
    """'0,30' / '−0,03' / '97' -> float (Romanian decimal comma, U+2212 minus)."""
    return float(s.replace("−", "-").replace(",", "."))


def doc_strings(path):
    """All string constants of make_doc.py (implicit concatenation already joined by the parser)
    and all lists made only of strings (the table rows)."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    consts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    lists = [[e.value for e in n.elts] for n in ast.walk(tree)
             if isinstance(n, ast.List) and n.elts
             and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in n.elts)]
    return "\n".join(consts), lists


def read(*names):
    """Concatenate results/<name>.csv for the names that exist."""
    files = [f"{ROOT}/results/{n}.csv" for n in names]
    return pd.concat([pd.read_csv(f) for f in files if os.path.exists(f)], ignore_index=True)


def main():
    text, lists = doc_strings(f"{ROOT}/docs/make_doc.py")
    out = []                                   # rows: item, doc value, csv value

    def add(item, doc, csv):
        out.append((item, doc, csv))

    def find(item, pattern):
        """Groups of the first match of pattern in the doc text (None + 'not found' row if absent)."""
        m = re.search(pattern, text)
        if m is None:
            out.append((item, None, None))
        return m

    # [1] H1 table: rows [label, "m [lo; hi]" at P = 24, same at P = 48]
    s2 = read("summary2_ci")
    s2 = s2[(s2.cfg == "burst_0.5") & (s2.amp == 5) & (s2.k == 1) & (s2.metric == "echo")]
    s2 = s2.set_index(["model", "period"])
    cell = re.compile(r"^(−?[\d,]+) \[(−?[\d,]+); (−?[\d,]+)\]$")
    for row in lists:
        if len(row) == 3 and row[0] in MODELS and all(cell.match(c) for c in row[1:]):
            for P, c in zip((24, 48), row[1:]):
                r = s2.loc[(MODELS[row[0]], P)]
                for part, v in zip(("mean", "ci_lo", "ci_hi"), cell.match(c).groups()):
                    add(f"H1 {row[0]}, P = {P}, {part}", num(v), r[part])

    # [2] H3 table: rows ["<label>, P = 24[ / 48]", 4 cells "a%[ / b%]"]
    h3 = read("h3_summary", "h3_summary_moirai", "h3_summary_t5")
    h3 = h3[(h3.amp == 5) & (h3.k == 1)].set_index(["model", "period", "variant"])
    for row in lists:
        m = re.match(r"^(.+), P = (24(?: / 48)?)$", row[0]) if len(row) == 5 else None
        if m and m.group(1) in MODELS:
            periods = [int(p) for p in m.group(2).split(" / ")]
            for how, c in zip(H3_VARIANTS, row[1:]):
                for P, v in zip(periods, re.findall(r"(\d+)%", c)):
                    add(f"H3 {m.group(1)}, P = {P}, {how} (reduction)", num(v) / 100,
                        h3.loc[(MODELS[m.group(1)], P, how), "reduction"])

    # [3] H3, Moirai: nan_mask echo below the clean twin
    m = find("H3 Moirai nan_mask echo", r"ecou (−?[\d,]+) la P = 24 și (−?[\d,]+) la P = 48")
    if m:
        for P, v in zip((24, 48), m.groups()):
            add(f"H3 Moirai, P = {P}, nan_mask echo", num(v), h3.loc[("moirai_2_small", P, "nan_mask"), "echo"])

    # [4] False-alarm cost at k = 1: mean(mae_<fill>) / mean(mae_full) − 1, per model and P
    mc = read("mask_cost", "mask_cost_moirai", "mask_cost_t5")
    mc = mc[mc.k == 1].groupby(["model", "period"]).mean(numeric_only=True)
    cost = {how: mc[f"mae_{how}"] / mc["mae_full"] - 1 for how in ("nan_mask", "interp", "seasonal")}
    chronos_tirex = ["chronos_bolt_small", "chronos_bolt_base", "chronos_2", "chronos_t5_small", "tirex"]
    pc = r"\+([\d,]+)%"                       # one percentage
    rng = r"\+([\d,]+)–([\d,]+)%"             # a range of percentages

    def add_range(item, m, values, scale=100):
        """Range 'lo–hi' of the doc vs. min / max of the CSV values (scale: 100 for %, 1 otherwise)."""
        if m:
            add(f"{item}, min", num(m.group(1)) / scale, values.min())
            add(f"{item}, max", num(m.group(2)) / scale, values.max())

    m = find("cost T5 nan_mask", r"inclusiv T5: " + pc + " / " + pc)
    if m:
        for P, v in zip((24, 48), m.groups()):
            add(f"cost nan_mask, Chronos T5, P = {P}", num(v) / 100, cost["nan_mask"][("chronos_t5_small", P)])
    add_range("cost nan_mask, Chronos (incl. T5) + TiRex",
              find("cost Chronos + TiRex", r"pierd puțin \(" + rng + r"\)"),
              cost["nan_mask"][cost["nan_mask"].index.get_level_values(0).isin(chronos_tirex)])
    add_range("cost nan_mask, TimesFM", find("cost TimesFM", r"TimesFM pierde " + rng),
              cost["nan_mask"]["timesfm_2p5"])
    m = find("cost Moirai nan_mask", r"Moirai pierde " + pc + " / " + pc)
    if m:
        for P, v in zip((24, 48), m.groups()):
            add(f"cost nan_mask, Moirai, P = {P}", num(v) / 100, cost["nan_mask"][("moirai_2_small", P)])
    add_range("cost interp, all 7 TSFMs", find("cost interp", r"costă la toate modelele \(" + rng + r"\)"),
              cost["interp"])
    add_range("cost seasonal, all 7 TSFMs", find("cost seasonal", r"costă doar " + rng), cost["seasonal"])

    # [5] ΔR² range: position after amplitude
    add_range("ΔR² (position after amplitude)", find("ΔR²", r"ΔR² = ([\d,]+)–([\d,]+)"),
              read("plaus_position_r2")["delta_r2"], scale=1)

    # Report: every check, then the differences (> TOL) and the patterns not found
    bad = 0
    print(f"{'check':<58} {'doc':>9} {'csv':>9} {'|Δ|':>7}")
    for item, doc, csv in out:
        if doc is None:
            bad += 1
            print(f"{item:<58} {'NOT FOUND in make_doc.py':>27}")
            continue
        d = abs(doc - csv)
        flag = d > TOL + 1e-9
        bad += flag
        print(f"{item:<58} {doc:>9.4f} {csv:>9.4f} {d:>7.4f}{'  <-- DIFF' if flag else ''}")
    print(f"\n{len(out)} checks, {bad} differences > {TOL} or not found")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
