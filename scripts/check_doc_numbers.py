"""Check the numbers of the POC document against results/<folder>/*.csv (report only).

    python scripts/check_doc_numbers.py [DOCX]     # default: docs/POC_ecoul_anomaliilor.docx
                                                   # exit code 1 if a number differs or is not found

The numbers are read from the generated docx (paragraphs + table rows, in document order), so
the check covers what the reader sees, whether make_doc.py wrote the number by hand or from a
CSV; regenerate the docx first (python scripts/make_doc.py). Each check finds a sentence or table
row with a regex and compares every number in it with its CSV value:
  - 5.2 H1 table (mean + 95% CI)                      <- summary2_ci.csv
  - 5.2 bimodal models (Chronos-2, Moirai): echo ranges, frac_high, k = 2   <- results/grid/grid2/
  - 5.3 persistence (echo by distance, patch shifts)  <- results/persistence/persist_series/
  - 5.3 Moirai at k = 2                               <- results/grid/grid2/
  - 5.3 exploratory T5 paragraph                      <- explore_t5_samples.csv
  - 5.4 interval widening (width_abs_in)              <- summary2_ci.csv
  - 5.5 H3 table + Moirai nan_mask echo               <- h3_summary{,_moirai,_t5}.csv
  - 5.5 false-alarm cost (mean MAE ratio − 1)         <- results/h3/mask_cost/
  - 5.6 ΔR² range                                     <- plaus_position_r2.csv
  - 5.6 decision rule: models meeting it (both readings), cells with CI (count and the cells named),
    cells with condition 3 on the mean               <- plaus_rule.csv (docs/PLAUS_design.md)
  - 5.6 exploratory ρ per amp. (echo vs. exceed_frac) <- grid2_exceed.csv (formula of plot_exceed)
  - 5.7 H4 table and exploratory table                <- h4_summary.csv, explore_h4_interp_summary.csv
  - 5.7 H4 and exploratory paragraphs (E8 range, E2 untreated range and cells ≥ 0.5 with their
    exceptions, F / K counts, ratios, seasonal_med3 at m = 2)
  - 5.1 baselines, 5.2 other bullets (P/4, Bolt, T5, TimesFM / TiRex, Spearman, level step)
                                                      <- results/grid/grid2/, parrot_agreement.csv
  - 6 "Stadiul ipotezelor" table (H1–H4 rows)         <- the files above
  - 5.8 real-data pilot: clusters, gate count, table (synthetic / real std / class / real mad),
    verdict counts and D, mad robustness, clean-MAE ratio, parroting   <- results/real/real_A_*.csv,
    summary2_ci.csv (classes recomputed from the CIs)
  - 5.9 real-data pilot, experiment B: gate count, main table (E8, E1, K nan_mask / interp, (ii),
    passes), verdict, interp cutting the daily profile, the reported models, med3 for them,
    exploratory table and paragraph   <- results/real/real_B_*.csv
  - 6 pilot row (A and B) and 7 pilot limitation (counts, D, models changing class under σ = mad)  <- the same
  - 7 T5 sampling noise (±x on the mean, ~x on a series) <- t5_seed_variability.csv (--t5-seeds)
  - 7 plausibility limitation: base models of the rule, T5 / Moirai meeting it (models, cells)  <- plaus_rule.csv
  - 5.6 series excluded before the contrasts (a_in threshold, trough / slope ranges)  <- plausibility_excluded.csv
  - 8 the P = 24 / P = 48 difference (Chronos-2, T5, Moirai, Bolt small)   <- summary2_ci.csv
Tolerance: |doc − csv| > max(0.005, half a unit of the last printed digit) is reported, so
rounding to the printed digits never counts as a difference (0.005 for "0,30" or "97%", 0.05
for "0,3"); percentages are compared as fractions. Claims written "≈ 0" / "≈ 1" (no decimals)
use 0.05. Bounds ("sub 0,3", "≤ 0,21", "mai mult de 100%") check the extreme value; counts
("4 din 14") must be exact.

Coverage: every number in the docx that could be a result (decimal with a comma, percentage,
low end of a percentage range, "N din M") is either covered by a check, a design constant /
threshold (EXCLUDE, with the reason), or listed as not covered."""

import os
import re
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from echo.models import MODELS, NAN_RULE, SHORT  # noqa: E402  (the model registry)
from echo.plausibility import rule_rows  # noqa: E402  (the 5 models of the plausibility rule)
from echo.paths import MODEL_DIRS, RESULT_DIRS, read_results, res_path  # noqa: E402  (results folders: echo/paths.py)
TOL = 0.005          # rounding to the printed digits never exceeds it
APPROX_TOL = 0.05    # for "≈ 0" / "≈ 1"

NUM = r"[−-]?\d+(?:,\d+)?"
G = f"({NUM})"       # one number, captured

# Labels in the docx -> model names in the CSVs (7 TSFMs, 2 parroting variants)
NAMES = [(m.label, m.name) for m in MODELS]      # from the registry (echo/models.py)
PARROTS = [("context parroting", "context_parrot"), ("context parroting fullP", "parrot_fullP")]
NATIVE_NAN = list(NAN_RULE)
H3_COLS = ["nan_mask", "nan_mask_center50", "interp", "seasonal"]     # the 4 repairs of the H3 table

# Numbers that could be results: percentage, low end of a percentage range, decimal, "N din M"
RESULT_TOKEN = re.compile(r"(?<![\w,])(?:\d+ din \d+|[−-]?\d+(?:,\d+)?%|\d+(?:,\d+)?(?=–[\d,]+%)|[−-]?\d+,\d+)")
# Design constants, thresholds and notation: (regex whose groups are the numbers, reason)
EXCLUDE = [
    (r"(?:IC|încredere) (95%)", "design: CI level"),
    (r"armonică \((0,3)\) \+ zgomot \((0,1)\)", "design: series"),
    (r"poziția în ciclu: (0,2)·P", "design: anomaly position"),
    (r"q(0,1)–q(0,9)", "notation: the q0.1–q0.9 interval"),
    (r"media pe fază \((0,125)\)", "theory: per-phase mean = 1/8"),
    (r"ecou ≥ (0,3) la cel puțin (2 din 5)", "H1 criterion"),
    (r"reducere ≥ (50%)", "H3 criterion"),
    (r"pragul (?:H1 )?\(?(0,3)", "H1 threshold"),
    (r"Pragul de (0,3) din H1 e o convenție", "H1 threshold: a convention"),
    (r"cu E2 ≥ (0,5) \(pragul „urmează tiparul” din regula B\) în", "H4 m = 2: the 'follows the pattern' bar of rule B"),
    (r"ecou > (0,5)", "frac_high threshold"),
    (r"peste (0,5)", "frac_high threshold"),
    (r"\[(−0,15); (0,15)\]", "H4 rule F"),
    (r"cel puțin (0,8)", "H4 rule K"),
    (r"e sub (0,2), deci", "H3 rule: reduction reported only above 0.2"),
    (r"cel puțin (5 din 6) replică", "pilot rule A"),
    (r"E8 ≥ (0,5)", "pilot rule B: K applies"),
    (r"și linia (0,8)", "pilot rule B: K line (figure caption)"),
]


def num(s):
    """'0,30' / '−0,03' / '97%' -> float (decimal comma, U+2212 minus, % sign dropped)."""
    return float(s.replace("−", "-").replace(",", ".").rstrip("%"))


def load_doc(path):
    """Docx as text: one line per paragraph / table row (cells joined by ' | '), in document
    order, plus the section heading of every line."""
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = Document(path)
    lines, heads, head = [], [], ""
    for el in d.element.body.iterchildren():
        tag = el.tag.split("}")[1]
        if tag == "p":
            p = Paragraph(el, d)
            if p.style.name.startswith("Heading"):
                head = p.text
            lines.append(p.text)
            heads.append(head)
        elif tag == "tbl":
            for row in Table(el, d).rows:
                lines.append(" | ".join(c.text for c in row.cells))
                heads.append(head)
    return "\n".join(lines), heads


def read(*names):
    """results/<folder>/<name>.csv (folder from echo/paths.py) for the names that exist, concatenated;
    a name of MODEL_DIRS (e.g. grid2, persist_series) = all its per-model CSVs (read_results)."""
    if len(names) == 1 and names[0] in MODEL_DIRS:
        return read_results(names[0], root=ROOT)
    files = [f"{ROOT}/{res_path(n + '.csv')}" for n in names]
    return pd.concat([pd.read_csv(f) for f in files if os.path.exists(f)], ignore_index=True)


def read_real(name):
    """results/real/<name>.csv (real-data pilot)."""
    return pd.read_csv(f"{ROOT}/{RESULT_DIRS['real']}/{name}.csv")


class Checker:
    """Finds claims in the docx text and compares their numbers with CSV values.

    rows: (item, doc value, csv value, tolerance, kind); kind = "=" (value), "≈" (APPROX_TOL),
    "≤" / "<" / ">" (bound on the extreme value), "#" (exact count); doc None = claim not found.
    covered: spans of the docx text checked by some row."""

    def __init__(self, text):
        self.text, self.rows, self.covered = text, [], []

    def find(self, item, pattern):
        m = re.search(pattern, self.text, re.M)
        if m is None:
            self.rows.append((item, None, None, TOL, "="))
        return m

    def _cover(self, m, g):
        self.covered.append(m.span(g))

    def value(self, item, m, g, csv, scale=1, tol=TOL, kind="="):
        """Number in group g (divided by scale: 100 for %) vs. csv; the tolerance is at least
        half a unit of the last printed digit (0.05 for "0,3")."""
        if m:
            self._cover(m, g)
            txt = m.group(g).rstrip("%")
            half = 0.5 * 10 ** -(len(txt.split(",")[1]) if "," in txt else 0) / scale
            self.rows.append((item, num(txt) / scale, float(csv), max(tol, half), kind))

    def range_(self, item, m, g_lo, g_hi, values, scale=1):
        """Range 'lo–hi' (groups g_lo, g_hi) vs. min / max of values."""
        self.value(f"{item}, min", m, g_lo, values.min(), scale)
        self.value(f"{item}, max", m, g_hi, values.max(), scale)

    def bound(self, item, m, g, values, strict, scale=1, above=False):
        """'≤ x' / 'sub x': the largest value must not exceed x (+ TOL for ≤);
        above=True: 'mai mult de x', the smallest value must be > x."""
        if m:
            self._cover(m, g)
            ext = values.min() if above else values.max()
            kind = ">" if above else "<" if strict else "≤"
            self.rows.append((item, num(m.group(g)) / scale, float(ext), TOL, kind))

    def exact(self, item, m, g, n):
        """An integer of the text (group g) vs. an exact count."""
        if m:
            self._cover(m, g)
            self.rows.append((item, int(m.group(g)), n, 0, "#"))

    def count(self, item, m, g_n, g_of, n, of):
        """'N din M' (groups g_n, g_of) vs. exact counts."""
        if m:
            self._cover(m, g_n), self._cover(m, g_of)
            self.rows.append((f"{item} (N)", int(m.group(g_n)), n, 0, "#"))
            self.rows.append((f"{item} (M)", int(m.group(g_of)), of, 0, "#"))

    def approx(self, item, m, target, values):
        """'≈ target' written without decimals: every value within APPROX_TOL (no docx span)."""
        if m:
            worst = values.iloc[(values - target).abs().argmax()]
            self.rows.append((item, float(target), float(worst), APPROX_TOL, "≈"))

    @staticmethod
    def failed(doc, csv, tol, kind):
        if doc is None:
            return True
        if kind == "<":
            return not csv < doc
        if kind == ">":
            return not csv > doc
        if kind == "≤":
            return csv > doc + tol + 1e-9
        return abs(doc - csv) > tol + 1e-9


def checks(c):
    """All the checks, section by section."""
    esc = re.escape
    # [A] CSV tables used below
    s2 = read("summary2_ci")
    s2 = s2[(s2.amp == 5) & (s2.k == 1)].set_index(["model", "period", "cfg", "metric"])
    echo = lambda m, P, cfg="burst_0.5": s2.loc[(m, P, cfg, "echo")]
    g2 = read("grid2")
    g2 = g2[g2.kind == "burst"].assign(high=lambda d: d.echo > 0.5)
    g2m = g2.groupby(["model", "period", "len_frac", "amp", "k"])[["echo", "high"]].mean()
    ps = read("persist_series")
    dist = ps[ps.test == "distance"].groupby(["model", "period", "gap"]).echo_phase.mean()
    patch = ps[ps.test == "patch"].groupby(["model", "period", "shift"]).echo_phase.mean()
    h3 = read("h3_summary", "h3_summary_moirai", "h3_summary_t5")
    h3 = h3[(h3.amp == 5) & (h3.k == 1)].set_index(["model", "period", "variant"])
    h4 = read("h4_summary").set_index(["model", "period", "remedy"])
    ex = read("explore_h4_interp_summary").set_index(["model", "period"])
    tsfm = [k for _, k in NAMES]
    mo = "moirai_2_small"

    # [B] 5.2 H1 table: "label | m [lo; hi] | m [lo; hi]"
    for label, key in NAMES + PARROTS:
        m = c.find(f"H1 table {label}", rf"^{esc(label)} \| {G} \[{G}; {G}\] \| {G} \[{G}; {G}\]$")
        for P, base in ((24, 1), (48, 4)):
            r = echo(key, P)
            for j, part in enumerate(("mean", "ci_lo", "ci_hi")):
                c.value(f"H1 table {label}, P = {P}, {part}", m, base + j, r[part])

    # [C] 5.2 bimodal models: Chronos-2 and Moirai bullets
    m = c.find("Chronos-2 bullet", rf"Chronos-2: ecou {G}–{G} la P = 24, dar ≈ 0 la P = 48\. .*?: {G}% dintre serii")
    c.range_("Chronos-2, burst P/2, P = 24, echo over 3/5/10σ", m, 1, 2,
             g2m.loc[("chronos_2", 24, 0.5, slice(None), 1), "echo"])
    c.approx("Chronos-2, burst P/2, P = 48, echo ≈ 0 over 3/5/10σ", m, 0,
             g2m.loc[("chronos_2", 48, 0.5, slice(None), 1), "echo"])
    c.value("Chronos-2, burst P/2, 5σ, P = 24, frac_high", m, 3, g2m.loc[("chronos_2", 24, 0.5, 5, 1), "high"], 100)
    m = c.find("Moirai bullet", rf"Moirai 2\.0: ecou {G} la P = 24, peste prag, și {G} la P = 48; la burst P {G} / {G}\. "
                                rf".*?la burst P, P = 24, {G}% dintre serii.*?La k = 2, ecoul e {G} la P = 24, dar {G}–{G} la P = 48")
    c.value("Moirai, burst P/2, 5σ, P = 24, echo", m, 1, echo(mo, 24)["mean"])
    c.value("Moirai, burst P/2, 5σ, P = 48, echo", m, 2, echo(mo, 48)["mean"])
    c.value("Moirai, burst P, 5σ, P = 24, echo", m, 3, echo(mo, 24, "burst_1.0")["mean"])
    c.value("Moirai, burst P, 5σ, P = 48, echo", m, 4, echo(mo, 48, "burst_1.0")["mean"])
    c.value("Moirai, burst P, 5σ, P = 24, frac_high", m, 5, g2m.loc[(mo, 24, 1.0, 5, 1), "high"], 100)

    def k2(P):
        """Moirai echo at k = 2, 5σ, burst P/2 and P."""
        s = g2m.loc[(mo, P, slice(None), 5, 2), "echo"]
        return s[s.index.get_level_values("len_frac").isin([0.5, 1.0])]
    c.value("Moirai, k = 2, P = 24, echo (largest |.| of burst P/2, P)", m, 6, k2(24).iloc[k2(24).abs().argmax()])
    c.range_("Moirai, k = 2, P = 48, echo over burst P/2, P", m, 7, 8, k2(48))

    # [D] 5.3 persistence: echo in the phase window by distance to the origin, patch shifts
    m = c.find("Bolt small persistence", rf"Bolt small, P = 48, ecoul scade {G} → {G} → {G} → {G}")
    for j, gap in enumerate((0, 6, 12, 24)):
        c.value(f"persistence Bolt small, P = 48, gap {gap}", m, j + 1, dist[("chronos_bolt_small", 48, gap)])
    m = c.find("Moirai persistence", rf"distanța față de origine \({G}–{G} la P = 24, {G}–{G} la P = 48.*?"
                                      rf"când anomalia e cu două perioade în urmă, e {G} la P = 24")
    c.range_("persistence Moirai, P = 24, over the distances", m, 1, 2, dist[(mo, 24)])
    c.range_("persistence Moirai, P = 48, over the distances", m, 3, 4, dist[(mo, 48)])
    c.value("Moirai, k = 2, burst P/2, 5σ, P = 24, echo", m, 5, g2m.loc[(mo, 24, 0.5, 5, 2), "echo"])
    m = c.find("T5 persistence", rf"Chronos T5 are la P = 24 un ecou în fereastra de fază de {G}–{G} .*?"
                                  rf"\(≈ {G}\).*?ecoul variază între {G} și {G} la mutări de ±3 pași")
    c.range_("persistence T5, P = 24, over the distances", m, 1, 2, dist[("chronos_t5_small", 24)])
    c.value("persistence T5, P = 48, mean of the distances", m, 3, dist[("chronos_t5_small", 48)].mean())
    c.range_("patch test T5, P = 24, over the shifts ±3", m, 4, 5, patch[("chronos_t5_small", 24)])

    # [D2] 5.3 exploratory T5 paragraph (explore_t5_samples.csv, --t5-samples)
    m = c.find("T5 exploratory", rf"La T5 \(P = 24\), ecoul crește cu distanța față de origine \({G} la gap 0, {G} la "
                                 rf"gap P/2\).*?ponderea seriilor care copiază anomalia \({G}% la gap 0 față de {G}% la gap P/2")
    et = read("explore_t5_samples")
    et = et[et.period == 24].assign(high=lambda d: d.echo_median > 0.5).groupby("gap")[["echo_median", "high"]].mean()
    for j, gap in enumerate((0, 12)):
        c.value(f"T5 exploratory, P = 24, gap {gap}, echo (medians)", m, j + 1, et.loc[gap, "echo_median"])
        c.value(f"T5 exploratory, P = 24, gap {gap}, share of series with echo > 0.5", m, j + 3,
                et.loc[gap, "high"], 100)

    # [E] 5.4 interval widening (width_abs_in), P = 24 / P = 48
    short = [(SHORT[n], n) for n in ("chronos_bolt_base", "chronos_bolt_small", "chronos_2", "tirex", "timesfm_2p5")]
    m = c.find("widening", "în unități de anomalie: " + ", ".join(rf"{esc(l)} {G} / {G}" for l, _ in short)
               + r" \(P = 24 / P = 48\)")
    for j, (label, key) in enumerate(short):
        for i, P in enumerate((24, 48)):
            c.value(f"widening {label}, P = {P}", m, 2 * j + i + 1,
                    s2.loc[(key, P, "burst_0.5", "width_abs_in"), "mean"])

    # [F] 5.5 H3 table: "label, P = 24 / 48 | a% / b% | ..." ("—" = not reported)
    cell = r"(\d+%|—) / (\d+%|—)"
    for label, key in NAMES:
        m = c.find(f"H3 table {label}", rf"^{esc(label)}, P = 24 / 48 \| " + r" \| ".join([cell] * 4) + "$")
        for j, how in enumerate(H3_COLS):
            for i, P in enumerate((24, 48)):
                g = 2 * j + i + 1
                r = h3.loc[(key, P, how)]
                if m and (m.group(g) == "—") != (not r["valid"]):
                    c.rows.append((f"H3 table {label}, P = {P}, {how}: '—' vs valid", None, None, TOL, "="))
                elif m and m.group(g) != "—":
                    c.value(f"H3 table {label}, P = {P}, {how}", m, g, r["reduction"], 100)
    m = c.find("Moirai nan_mask echo", rf"ecou {G} la P = 24 și {G} la P = 48\)")
    for i, P in enumerate((24, 48)):
        c.value(f"H3 Moirai, P = {P}, nan_mask echo", m, i + 1, h3.loc[(mo, P, "nan_mask"), "echo"])

    # [G] 5.5 false-alarm cost at k = 1: mean(mae_<fill>) / mean(mae_full) − 1
    mc = read("mask_cost")
    mc = mc[mc.k == 1].groupby(["model", "period"]).mean(numeric_only=True)
    cost = {how: mc[f"mae_{how}"] / mc["mae_full"] - 1 for how in ("nan_mask", "interp", "seasonal")}
    nan = cost["nan_mask"]
    m = c.find("cost paragraph", rf"inclusiv T5: \+{G}% / \+{G}%\) și TiRex pierd puțin \(\+{G}–{G}%\), "
                                 rf"dar TimesFM pierde \+{G}–{G}%.*?Moirai pierde \+{G}% / \+{G}%.*?"
                                 rf"costă la toate modelele \(\+{G}–{G}%\).*?costă doar \+{G}–{G}%")
    c.value("cost nan_mask, T5, P = 24", m, 1, nan[("chronos_t5_small", 24)], 100)
    c.value("cost nan_mask, T5, P = 48", m, 2, nan[("chronos_t5_small", 48)], 100)
    c.range_("cost nan_mask, Chronos (incl. T5) + TiRex", m, 3, 4,
             nan[nan.index.get_level_values(0).isin(NATIVE_NAN)], 100)
    c.range_("cost nan_mask, TimesFM", m, 5, 6, nan["timesfm_2p5"], 100)
    c.value("cost nan_mask, Moirai, P = 24", m, 7, nan[(mo, 24)], 100)
    c.value("cost nan_mask, Moirai, P = 48", m, 8, nan[(mo, 48)], 100)
    c.range_("cost interp, 7 TSFMs", m, 9, 10, cost["interp"], 100)
    c.range_("cost seasonal, 7 TSFMs", m, 11, 12, cost["seasonal"], 100)

    # [H] 5.6 ΔR² range
    m = c.find("ΔR²", rf"ΔR² = {G}–{G}")
    c.range_("ΔR² (position after amplitude)", m, 1, 2, rule_rows(read("plaus_position_r2"))["delta_r2"])

    # [H1] 5.6 decision rule (docs/PLAUS_design.md): plaus_rule.csv, unit = the model
    pr = read("plaus_rule")
    yes = lambda col: pr[col].astype(str) == "True"
    cells, models = pr["level"] == "cell", pr["level"] == "model"
    m = c.find("5.6 plausibility rule", r"Regula de decizie, fixată înainte de rulare \(docs/PLAUS_design\.md\), nu e "
                                        rf"îndeplinită de niciun model, deci ipoteza e respinsă\. Pe celule individuale, toate "
                                        rf"trei condițiile țin în {G} din {G} \(([^)]*)\), sau în {G} dacă condiția 3 se "
                                        r"citește doar pe medie\.")
    if m:
        for rd in ("mean", "ci"):
            c.rows.append((f"5.6 rule: models meeting it, reading {rd} (doc: niciun = 0)", 0,
                           int((models & yes(f"met_{rd}")).sum()), 0, "#"))
    c.count("5.6 rule: cells meeting all 3 conditions with CI", m, 1, 2, int((cells & yes("met_ci")).sum()),
            int(cells.sum()))
    if m:
        pos = {"pe vale": "trough", "pe pantă": "slope"}
        got = set()
        for part in m.group(3).split("; "):
            lab, P, where = part.split(", ")
            got.add(({v: k for k, v in SHORT.items()}[lab], int(P.removeprefix("P = ")), pos[where]))
        want = {(a, int(b), d) for a, b, d in pr[cells & yes("met_ci")][["model", "period", "label"]].values}
        c.rows.append(("5.6 rule: the cells named (1 = as the CSV)", int(got == want), 1, 0, "#"))
    c.exact("5.6 rule: cells with condition 3 on the mean (condition 2 with CI)", m, 4,
            int((cells & yes("cond1") & yes("cond2_ci") & yes("cond3_mean")).sum()))
    c.exact("5.6 rule: cells with conditions 2 and 3 on the mean", m, 4, int((cells & yes("met_mean")).sum()))

    # [H2] 5.6 exploratory: Spearman echo vs. exceed_frac at fixed amplitude ("ρ per amp." in
    # figures/grid/exceed_echo.png), recomputed from grid2_exceed.csv exactly as plot_exceed does
    gx = read("grid2_exceed")
    gx = gx[(gx.kind == "burst") & (gx.len_frac == 0.5) & (gx.k == 1)]

    def rho_amp(key, P):
        g = gx[(gx.model == key) & (gx.period == P)]
        return np.nanmean([ga["exceed_frac"].corr(ga["echo"], method="spearman") for _, ga in g.groupby("amp")])
    m = c.find("5.6 exploratory ρ per amp.", rf"TiRex P = 48 \({G}\), Moirai P = 48 \({G}\), TimesFM P = 24 \({G}\), "
                                            rf"Bolt small P = 24 \({G}\)\. .*?\(TiRex P = 24: {G}; Bolt small P = 48: "
                                            rf"\+{G}; Bolt base P = 24: \+{G}\)")
    for j, (key, P) in enumerate([("tirex", 48), (mo, 48), ("timesfm_2p5", 24), ("chronos_bolt_small", 24),
                                  ("tirex", 24), ("chronos_bolt_small", 48), ("chronos_bolt_base", 24)]):
        c.value(f"ρ per amp. (echo vs. exceed_frac), {key}, P = {P}", m, j + 1, rho_amp(key, P))

    # [I] 5.7 H4 table: "label, P | E1 / E2 / E4 / E8 (untreated) | same (nan_mask) | ratio [lo; hi] | K"
    e4 = " / ".join([G] * 4)
    for label, key in NAMES:
        for P in (24, 48):
            m = c.find(f"H4 table {label}, P = {P}",
                       rf"^{esc(label)}, P = {P} \| {e4} \| {e4} \| {G} \[{G}; {G}\] \| (da|nu)$")
            for j, how in enumerate(("untreated", "nan_mask")):
                for i, e in enumerate((1, 2, 4, 8)):
                    c.value(f"H4 table {label}, P = {P}, {how} E{e}", m, 4 * j + i + 1,
                            h4.loc[(key, P, how), f"E{e}"])
            for i, col in enumerate(("ratio8", "ratio8_lo", "ratio8_hi")):
                c.value(f"H4 table {label}, P = {P}, nan_mask {col}", m, 9 + i, h4.loc[(key, P, "nan_mask"), col])
            if m:
                c.rows.append((f"H4 table {label}, P = {P}, K (da = 1)", int(m.group(12) == "da"),
                               int(h4.loc[(key, P, "nan_mask"), "K"]), 0, "#"))

    # [J] 5.7 exploratory table: "label, P | E1 [lo; hi] | ratio [lo; hi] | ratio with nan_mask"
    for label, key in NAMES:
        if key not in NATIVE_NAN:
            continue
        for P in (24, 48):
            m = c.find(f"explore table {label}, P = {P}",
                       rf"^{esc(label)}, P = {P} \| {G} \[{G}; {G}\] \| {G} \[{G}; {G}\] \| {G}$")
            for i, col in enumerate(("E1", "E1_lo", "E1_hi", "ratio8", "ratio8_lo", "ratio8_hi")):
                c.value(f"explore table {label}, P = {P}, interp {col}", m, i + 1, ex.loc[(key, P), col])
            c.value(f"explore table {label}, P = {P}, nan_mask ratio8", m, 7, h4.loc[(key, P, "nan_mask"), "ratio8"])

    # [L] 5.7 paragraphs after the H4 table
    un = lambda k, P, col: h4.loc[(k, P, "untreated"), col]
    nm = lambda k, P, col: h4.loc[(k, P, "nan_mask"), col]
    m = c.find("H4 paragraph", rf"tiparul recurent \(E8 = {G}–{G}\), iar unele filtrează deja evenimentul unic "
                               rf"\(E1 ≤ {G} la TiRex la P = 24, la Chronos-2 și T5 la P = 48; TimesFM {G} la ambele\)")
    c.range_("H4 untreated E8, 7 TSFMs", m, 1, 2, pd.Series([un(k, P, "E8") for k in tsfm for P in (24, 48)]))
    c.bound("H4 untreated E1 ≤ x: TiRex 24, Chronos-2 48, T5 48 (largest)", m, 3,
            pd.Series([un("tirex", 24, "E1"), un("chronos_2", 48, "E1"), un("chronos_t5_small", 48, "E1")]), False)
    for P in (24, 48):
        c.value(f"H4 untreated E1, TimesFM, P = {P}", m, 4, un("timesfm_2p5", P, "E1"))
    m = c.find("H4 nan_mask bullet", rf"F e îndeplinit în toate cele {G} celule \(Moirai la P = 48 la limită: E1 = {G}\)\. "
                                     rf".*?\(K pică în {G} din {G} celule\).*?TimesFM \(interpolare liniară, raport {G} / {G}\) "
                                     rf"și Moirai \(media cauzală, {G} / {G}\)\. Cu NaN nativ, raportul e {G}–{G}\.")
    cells = [(k, P) for k in tsfm for P in (24, 48)]
    c.exact("H4 nan_mask: cells with F", m, 1, int(sum(bool(nm(k, P, "F")) for k, P in cells)))
    c.value("H4 nan_mask E1, Moirai, P = 48", m, 2, nm(mo, 48, "E1"))
    c.count("H4 nan_mask: K fails", m, 3, 4, int(sum(not nm(k, P, "K") for k, P in cells)), len(cells))
    for j, (key, P) in enumerate([("timesfm_2p5", 24), ("timesfm_2p5", 48), (mo, 24), (mo, 48)]):
        c.value(f"H4 nan_mask ratio8, {key}, P = {P}", m, 5 + j, nm(key, P, "ratio8"))
    r8 = pd.Series([nm(k, P, "ratio8") for k in NATIVE_NAN for P in (24, 48)])
    c.range_("H4 nan_mask ratio8, native-NaN models", m, 9, 10, r8)
    m = c.find("H4 seasonal_med3 bullet", rf"F și K îndeplinite în {G} din {G} celule.*?apariția de acum două perioade "
                                          rf"\(ecou {G}–{G}\)")
    sm = lambda k, P, col: h4.loc[(k, P, "seasonal_med3"), col]
    c.count("H4 seasonal_med3: cells with F and K", m, 1, 2,
            int(sum(bool(sm(k, P, "F")) and bool(sm(k, P, "K")) for k, P in cells)), len(cells))
    c.range_("H4 seasonal_med3 E2, 7 TSFMs", m, 3, 4, pd.Series([sm(k, P, "E2") for k, P in cells]))
    m = c.find("H4 m = 2 sentence", rf"tratează deja m = 2 ca tipar: fără remediere, E2 e între {G} și {G}, cu E2 ≥ 0,5 "
                                    rf"\(pragul „urmează tiparul” din regula B\) "
                                    rf"în {G} din {G} celule(?: \(excepția: ([^)]*)\))?\. Cu seasonal_med3, E2 rămâne "
                                    rf"cel mult {G}\.")
    e2u = pd.Series([un(k, P, "E2") for k, P in cells])
    c.range_("H4 untreated E2, 7 TSFMs", m, 1, 2, e2u)
    c.count("H4 untreated E2 ≥ 0.5, cells", m, 3, 4, int((e2u >= 0.5).sum()), len(cells))
    if m:
        lab = dict((k, l) for l, k in NAMES)
        want = sorted(f"{lab[k]} la P = {P}" for k, P in cells if un(k, P, "E2") < 0.5)
        got = sorted(x for x in (m.group(5) or "").split(", ") if x)
        c.rows.append(("H4 untreated E2 < 0.5: the cells named (1 = as the CSV)", int(got == want), 1, 0, "#"))
    c.bound("H4 seasonal_med3 E2 ≤ x, 7 TSFMs (largest)", m, 6, pd.Series([sm(k, P, "E2") for k, P in cells]), False)

    # [M] 5.7 exploratory paragraph
    m = c.find("explore paragraph", rf"E1 ≈ 0 \(≤ {G}\) la {G} din {G} celule\. Excepția e TiRex la P = 48 \({G}; fără "
                                    rf"remediere {G}, cu NaN {G}\)\..*?\(raport {G}–{G}, față de {G}–{G} cu NaN\)\. "
                                    rf"Pierderea lui TimesFM cu nan_mask \({G} / {G}\)")
    e1 = ex["E1"]
    c.bound("explore E1 ≤ x, the 9 cells without TiRex P = 48 (largest)", m, 1, e1.drop(("tirex", 48)), False)
    c.count("explore: cells with E1 ≤ 0,05 (printed)", m, 2, 3, int((e1.round(2) <= 0.05).sum()), len(e1))
    c.value("explore E1 with interp, TiRex, P = 48", m, 4, e1[("tirex", 48)])
    c.value("H4 untreated E1, TiRex, P = 48", m, 5, un("tirex", 48, "E1"))
    c.value("H4 nan_mask E1, TiRex, P = 48", m, 6, nm("tirex", 48, "E1"))
    c.range_("explore ratio8 with interp, 10 cells", m, 7, 8, ex["ratio8"])
    c.range_("H4 nan_mask ratio8, native-NaN models (explore paragraph)", m, 9, 10, r8)
    for j, P in enumerate((24, 48)):
        c.value(f"H4 nan_mask ratio8, TimesFM, P = {P} (explore paragraph)", m, 11 + j, nm("timesfm_2p5", P, "ratio8"))

    # [N] 5.1 baselines, at the H1 configuration (burst P/2, 5σ, k = 1), both P
    m = c.find("5.1 baselines", rf"seasonal naive {G}, media pe fază {G}, mediana pe fază ≈ {G}\.")
    for j, key in enumerate(("seasonal_naive", "seasonal_mean", "seasonal_median")):
        for P in (24, 48):
            c.value(f"5.1 {key}, burst P/2, 5σ, P = {P}", m, j + 1, echo(key, P)["mean"])

    # [O] 5.2 other bullets (k = 1; "all amplitudes" = 3, 5, 10σ)
    b1 = g2m.xs(1, level="k")["echo"]
    sel = lambda models, lf: b1[b1.index.get_level_values("model").isin(models)].xs(lf, level="len_frac")
    m = c.find("5.2 duration bullet", rf"anomaliile de P/4 au ecou ≤ {G} la toate modelele, cu excepția Moirai la "
                                      rf"P = 48, 3σ \({G}\); de la P/2 în sus, Chronos-Bolt are ecou {G}–{G}, "
                                      rf"iar la burst P {G}–{G}\.")
    p4 = sel(tsfm, 0.25)
    c.bound("P/4: largest echo, 7 TSFMs, all amplitudes, both P, without Moirai P = 48 3σ", m, 1,
            p4.drop((mo, 48, 3)), False)
    c.value("P/4: Moirai, P = 48, 3σ", m, 2, p4[(mo, 48, 3)])
    bolt = ["chronos_bolt_small", "chronos_bolt_base"]
    c.range_("Bolt (small, base), burst P/2, all amplitudes, both P", m, 3, 4, sel(bolt, 0.5))
    c.range_("Bolt (small, base), burst P, all amplitudes, both P", m, 5, 6, sel(bolt, 1.0))
    m = c.find("5.2 T5 bullet", rf"Chronos T5: sub prag la burst P/2 \({G} / {G}\), peste el doar la burst P, P = 24 \({G}\)")
    c.value("T5, burst P/2, 5σ, P = 24", m, 1, echo("chronos_t5_small", 24)["mean"])
    c.value("T5, burst P/2, 5σ, P = 48", m, 2, echo("chronos_t5_small", 48)["mean"])
    c.value("T5, burst P, 5σ, P = 24", m, 3, echo("chronos_t5_small", 24, "burst_1.0")["mean"])
    m = c.find("5.2 TimesFM / TiRex bullet", rf"TimesFM și TiRex: ecou ≤ {G} la burst P/2, indiferent de amplitudine")
    c.bound("TimesFM, TiRex, burst P/2, all amplitudes, both P (largest)", m, 1, sel(["timesfm_2p5", "tirex"], 0.5), False)
    pa = read("parrot_agreement").set_index(["model", "parrot", "period", "len_frac"])
    m = c.find("5.2 Spearman", rf"Chronos-2 la P = 24: {G} \[{G}; {G}\]\)")
    r = pa.loc[("chronos_2", "context_parrot", 24, 0.5)]
    for j, col in enumerate(("spearman", "ci_lo", "ci_hi")):
        c.value(f"Spearman Chronos-2 vs context parroting, burst P/2, P = 24, {col}", m, j + 1, r[col])
    gl = read("grid2")
    lv = gl[(gl.kind == "level") & (gl.k == 1)].groupby(["model", "amp", "period"]).echo.mean()
    m = c.find("5.2 level step", rf"\({G}–{G} la 5σ și 10σ; {G}–{G} la 3σ\).*?dă ≈ {G}\.")
    cp = lv["context_parrot"]
    c.range_("level P, context parroting, 5σ and 10σ, both P", m, 1, 2, cp.loc[[5, 10]])
    c.range_("level P, context parroting, 3σ, both P", m, 3, 4, cp.loc[3])
    c.value("level P, parroting fullP, mean over amplitudes and P", m, 5, lv["parrot_fullP"].mean())

    # [P] 5.5: Moirai nan_mask reduction above 100%
    m = c.find("Moirai > 100%", rf"masca NaN \(nan_mask\) reduce ecoul cu mai mult de {G}%")
    c.bound("H3 Moirai nan_mask reduction, both P (smallest)", m, 1,
            h3.loc[(mo, slice(None), "nan_mask"), "reduction"], False, scale=100, above=True)

    # [H1b] 7 plausibility limitation: plaus_rule.csv, the reported_* rows (T5, Moirai; docs/PLAUS_design.md, note 5)
    m = c.find("7 plausibility limitation", rf"Regula de plauzibilitate a fost fixată și evaluată pe cele {G} modele de "
                                            r"bază; Chronos T5 și Moirai au fost rulate ulterior \(9 dec\.\) și raportate "
                                            r"separat, în afara verdictului: nici ele nu îndeplinesc regula, în nicio celulă")
    c.exact("7 plausibility: base models of the rule", m, 1, int((pr["level"] == "model").sum()))
    if m:
        met = lambda lev: int(((pr["level"] == lev) & (yes("met_mean") | yes("met_ci"))).sum())
        c.rows.append(("7 plausibility: T5 / Moirai meeting the rule, either reading (doc: nici ele = 0)", 0,
                       met("reported_model"), 0, "#"))
        c.rows.append(("7 plausibility: T5 / Moirai cells meeting all 3 conditions, either reading (doc: în nicio "
                       "celulă = 0)", 0, met("reported_cell"), 0, "#"))

    # [H1c] 5.6 series excluded before the contrasts: plausibility_excluded.csv, positions labelled by their mean
    # level (level_label, as position_shift); the threshold = the min_amp default of plausibility_summary
    import inspect
    from echo.plausibility import level_label, plausibility_summary
    px = read("plausibility_excluded")
    plab = px["level"].map(level_label)
    min_amp = inspect.signature(plausibility_summary).parameters["min_amp"].default
    m = c.find("5.6 excluded series", rf"ar fi sub {G}σ \(a_in < {G}σ\) sunt excluse înainte de calcul, aceleași pentru "
                                      rf"toate modelele.*?Se pierd {G}–{G} din {G} de serii în vale și {G}–{G} pe pantă")
    c.value("5.6 excluded: a_in threshold (σ)", m, 1, min_amp)
    c.value("5.6 excluded: a_in threshold (σ), again", m, 2, min_amp)
    c.range_("5.6 excluded at the trough positions", m, 3, 4, px.loc[plab == "trough", "up_excluded"])
    c.exact("5.6 excluded: series per position", m, 5, int(px["n"].max()))
    c.range_("5.6 excluded at the slope positions", m, 6, 7, px.loc[plab == "slope", "up_excluded"])

    # [S] 8 the P = 24 / P = 48 difference: summary2_ci.csv, burst P/2, 5σ, k = 1
    s8 = read("summary2_ci")
    s8 = s8[(s8.cfg == "burst_0.5") & (s8.amp == 5) & (s8.k == 1) & (s8.metric == "echo")].set_index(["model", "period"])["mean"]
    m = c.find("8 P = 24 / 48", rf"\(Chronos-2: {G} → {G}; T5: {G} → {G}\)\. La Moirai ecoul doar scade \({G} → {G}\), "
                                rf"iar la Bolt small crește \({G} → {G}\)")
    for j, key in enumerate(("chronos_2", "chronos_t5_small", "moirai_2_small", "chronos_bolt_small")):
        for g, P in ((2 * j + 1, 24), (2 * j + 2, 48)):
            c.value(f"8 P = 24 / 48: {key}, P = {P}", m, g, s8[key, P])

    # [Q] 7 T5 sampling noise: definitions in echo.grid.seed_spread
    sys.path.insert(0, ROOT)
    from echo.grid import seed_spread
    m = c.find("T5 sampling noise", rf"media ecoului variază cu cel mult ±{G} între seed-uri \(P = 24; ±{G} la "
                                    rf"P = 48\), iar o serie individuală cu ~{G}\.")
    if os.path.exists(f"{ROOT}/{res_path('t5_seed_variability.csv')}"):
        spread, tab = seed_spread(read("t5_seed_variability"))
        half = tab.groupby("period")["mean_halfrange"].max()
        c.value("T5 mean echo across 3 seeds: largest half-range, P = 24", m, 1, half[24])
        c.value("T5 mean echo across 3 seeds: largest half-range, P = 48", m, 2, half[48])
        c.value("T5 single series: mean SD across 3 seeds", m, 3, spread["series_sd"])
    elif m:
        c.rows.append((f"T5 sampling noise: {res_path('t5_seed_variability.csv')} missing", None, None, TOL, "="))

    # [R] 5.8 real-data pilot (experiment A): results/real/real_A_*.csv + summary2_ci.csv
    rs = read_real("real_A_summary")

    def rr(model, sd="std", amp=5, k=1, metric="echo"):
        r = rs[(rs.model == model) & (rs.sd_method == sd) & (rs.len_frac == 0.5) & (rs.amp == amp)
               & (rs.k == k) & (rs.metric == metric)]
        return r.iloc[0]
    vd = {sd: read_real(f"real_A_verdict{'' if sd == 'std' else '_mad'}").set_index("model") for sd in ("std", "mad")}
    grp = read_real("real_A_group").set_index("sd_method")
    gate = read_real("real_A_gate")
    cls = lambda r: "peste" if r["ci_lo"] > 0.3 else "sub" if r["ci_hi"] < 0.3 else "nedecisă"
    syn_ro = {"above": "peste", "below": "sub", "undecided": "nedecisă"}
    m = c.find("5.8 intro", rf"săptămâni ISO \({G} de clustere\).*?valorile exacte \({G} din {G} de verificări\)")
    c.exact("5.8 clusters (ISO weeks)", m, 1, int(rs["n_clusters"].max()))
    c.count("5.8 gate A checks passed", m, 2, 3, int(gate["ok"].sum()), len(gate))
    ci3 = rf"{G} \[{G}; {G}\]"
    for label, key in NAMES:
        m = c.find(f"5.8 table {label}", rf"^{esc(label)} \| {ci3} \| {ci3} \| (.+?) \| {ci3}$")
        for j, (src, part) in enumerate([(echo(key, 24), p) for p in ("mean", "ci_lo", "ci_hi")]
                                        + [(rr(key), p) for p in ("mean", "ci_lo", "ci_hi")]):
            c.value(f"5.8 table {label}, {'synthetic P = 24' if j < 3 else 'real std'} {part}", m, j + 1, src[part])
        for j, part in enumerate(("mean", "ci_lo", "ci_hi")):
            c.value(f"5.8 table {label}, real mad {part}", m, 8 + j, rr(key, "mad")[part])
        if m:
            want = (f"{syn_ro[vd['std'].loc[key, 'synthetic']]} → {cls(rr(key))}" if key in vd["std"].index
                    else "— (raportat)")
            c.rows.append((f"5.8 table {label}, class '{m.group(7)}' (1 = as recomputed)", int(m.group(7) == want),
                           1, 0, "#"))
    m = c.find("5.8 verdict", rf"A (replică|nu replică)\. {G} din {G} modele replică și {G} din {G} contrazic\. "
                              rf".*?D = {ci3}\.")
    v = vd["std"]
    rep_, con_ = int(v["replicates"].sum()), int(v["contradicts"].sum())
    if m:
        c.rows.append(("5.8 verdict word (1 = as the rule gives)", int((m.group(1) == "replică")
                       == (con_ == 0 and rep_ >= 5)), 1, 0, "#"))
    c.count("5.8 verdict std: replicate", m, 2, 3, rep_, len(v))
    c.count("5.8 verdict std: contradict", m, 4, 5, con_, len(v))
    for j, col in enumerate(("D", "ci_lo", "ci_hi")):
        c.value(f"5.8 D (high − low), std, {col}", m, 6 + j, grp.loc["std", col])
    v = vd["mad"]
    contra = list(v[v["contradicts"]].index)
    lab = dict((k, l) for l, k in NAMES)
    m = c.find("5.8 mad paragraph", rf"Cu aceeași regulă: {G} din {G} replică și {G} din {G} contrazic \("
               + ", ".join(rf"{esc(lab[k])} {ci3}" for k in contra) + rf"\); D = {ci3}\. .*?"
               rf"\({G} la 3σ, {G} la 5σ\), la TimesFM scade \({G} la 3σ, {G} la 5σ\)")
    c.count("5.8 mad: replicate", m, 1, 2, int(v["replicates"].sum()), len(v))
    c.count("5.8 mad: contradict", m, 3, 4, int(v["contradicts"].sum()), len(v))
    g = 5
    for k in contra:
        for part in ("mean", "ci_lo", "ci_hi"):
            c.value(f"5.8 mad {k} {part}", m, g, rr(k, "mad")[part])
            g += 1
    for col in ("D", "ci_lo", "ci_hi"):
        c.value(f"5.8 D (high − low), mad, {col}", m, g, grp.loc["mad", col])
        g += 1
    for key in ("chronos_bolt_base", "timesfm_2p5"):
        for amp in (3, 5):
            c.value(f"5.8 {key}, std, {amp}σ", m, g, rr(key, amp=amp)["mean"])
            g += 1
    mae = rs[rs.metric == "mae_clean"].set_index("model")["mean"]
    m = c.find("5.8 MAE + parroting", rf"MAE-ul prognozei curate e {G}–{G} din cel al seasonal naive.*?"
                                      rf"zile reale \({ci3}, cu o abatere de {G} și în afara.*?anomalia \({ci3}\)")
    c.range_("5.8 clean MAE / seasonal naive, 7 TSFMs", m, 1, 2, (mae / mae["seasonal_naive"])[tsfm])
    for j, part in enumerate(("mean", "ci_lo", "ci_hi")):
        c.value(f"5.8 context parroting, k = 1, {part}", m, 3 + j, rr("context_parrot")[part])
        c.value(f"5.8 context parroting, k = 2, {part}", m, 7 + j, rr("context_parrot", k=2)[part])
    c.value("5.8 context parroting, k = 1, control", m, 6, rr("context_parrot", metric="control")["mean"])

    # [R2] 5.8 pilot in section 6 (status row) and section 7 (limitation): counts, D, the models
    # that change class under σ = mad (names compared with real_A_verdict_mad.csv)
    short_ro = SHORT
    flip = " și ".join(short_ro[k] for k in contra)
    v = vd["std"]
    m = c.find("status pilot A", rf"^Pilot \| A (replică|nu replică), B .*? pe date reale .*? \| Consumul din Germania "
                                 rf"\({G} de ferestre, {G} de clustere\), .*?: {G} din {G} modele replică, {G} din {G} "
                                 rf"contrazic; D = {ci3}\. Robustețe cu σ din MAD: {G} din {G} replică, (.+?) trec de")
    if m:
        c.rows.append(("status pilot A: verdict word (1 = as the rule gives)", int((m.group(1) == "replică")
                       == (con_ == 0 and rep_ >= 5)), 1, 0, "#"))
        c.rows.append((f"status pilot A: mad class changes '{m.group(13)}' (1 = as the CSV)", int(m.group(13) == flip),
                       1, 0, "#"))
    c.exact("status pilot A: windows", m, 2, int(rr("tirex")["n"]))
    c.exact("status pilot A: clusters", m, 3, int(rs["n_clusters"].max()))
    c.count("status pilot A: replicate", m, 4, 5, rep_, len(v))
    c.count("status pilot A: contradict", m, 6, 7, con_, len(v))
    for j, col in enumerate(("D", "ci_lo", "ci_hi")):
        c.value(f"status pilot A: D, std, {col}", m, 8 + j, grp.loc["std", col])
    c.count("status pilot A: mad replicate", m, 11, 12, int(vd["mad"]["replicates"].sum()), len(vd["mad"]))
    m = c.find("7 limitation (pilot)", r"cu σ din MAD, (.+?) trec de partea cealaltă a pragului \(5\.8\)")
    if m:
        c.rows.append((f"7 limitation: mad class changes '{m.group(1)}' (1 = as the CSV)", int(m.group(1) == flip),
                       1, 0, "#"))

    # [R3] 5.9 real-data pilot, experiment B (+ its part of the section 6 row)
    bs = read_real("real_B_summary")
    bsi = bs.set_index(["model", "remedy"])
    bv = read_real("real_B_verdict").set_index("model")
    bg = read_real("real_B_gate")
    bx = read_real("real_B_explore")
    nat_b = list(NAN_RULE)
    rep_b = ["moirai_2_small", "timesfm_2p5"]
    xv = lambda kind, mdl, cell: bx[(bx.kind == kind) & (bx.model == mdl) & (bx.cell == cell)]["mean"].iloc[0]
    app = bv[bv.applicable]
    n_app, n_pass = len(app), int(app.passes.sum())
    m = c.find("5.9 intro", rf"cu experimentul A \({G} din {G} de verificări\)")
    c.count("5.9 gate B checks passed", m, 1, 2, int(bg["ok"].sum()), len(bg))
    for label, key in NAMES:
        tag = " (raportat)" if key in rep_b else ""
        m = c.find(f"5.9 table {label}", rf"^{esc(label + tag)} \| {G} \| {G} \| {ci3} \| {ci3} \| {ci3} \| (da|nu|— \(raportat\))$")
        n, i = bsi.loc[(key, "nan_mask")], bsi.loc[(key, "interp")]
        c.value(f"5.9 table {label}, E8 untreated", m, 1, bsi.loc[(key, "untreated"), "E8"])
        c.value(f"5.9 table {label}, E1 nan_mask", m, 2, n["E1"])
        for j, col in enumerate(("ratio8", "ratio8_lo", "ratio8_hi")):
            c.value(f"5.9 table {label}, K nan_mask {col}", m, 3 + j, n[col])
            c.value(f"5.9 table {label}, K interp {col}", m, 6 + j, i[col])
        for j, col in enumerate(("diff_interp", "diff_lo", "diff_hi")):
            c.value(f"5.9 table {label}, (ii) {col}", m, 9 + j, n[col])
        if m:
            want = ("da" if bv.loc[key, "passes"] else "nu") if key in nat_b else "— (raportat)"
            c.rows.append((f"5.9 table {label}, passes '{m.group(12)}' (1 = as the verdict CSV)",
                           int(m.group(12) == want), 1, 0, "#"))
    k_nan = pd.Series([bsi.loc[(k, "nan_mask"), "ratio8"] for k in nat_b])
    k_int = pd.Series([bsi.loc[(k, "interp"), "ratio8"] for k in nat_b])
    m = c.find("5.9 verdict", rf"B (replică|nu replică|e neconcludent)\. {G} din {G} modele cu NaN nativ sunt aplicabile "
                              rf"și {G} din {G} trec \(i\) și \(ii\): raportul K e {G}–{G} cu nan_mask și între {G} și {G} cu interp\.")
    if m:
        ok_b = n_app >= 3 and n_app - n_pass <= 1
        want = "replică" if ok_b else ("e neconcludent" if n_app < 3 else "nu replică")
        c.rows.append(("5.9 verdict word (1 = as the rule gives)", int(m.group(1) == want), 1, 0, "#"))
    c.count("5.9 applicable native-NaN models", m, 2, 3, n_app, len(nat_b))
    c.count("5.9 applicable models passing (i) and (ii)", m, 4, 5, n_pass, n_app)
    c.range_("5.9 K nan_mask, native-NaN models", m, 6, 7, k_nan)
    c.range_("5.9 K interp, native-NaN models", m, 8, 9, k_int)
    ni = bs[(bs.model == "seasonal_naive") & (bs.remedy == "interp")].iloc[0]
    m = c.find("5.9 interp cuts the profile", rf"seasonal naive dă {G} cu interp la m = 1 și {G} la m = 8")
    c.value("5.9 seasonal naive, interp, E1", m, 1, ni["E1"])
    c.value("5.9 seasonal naive, interp, E8", m, 2, ni["E8"])
    m = c.find("5.9 reported models", rf"\(diferență {G}; raport {G}\).*?Raportul de {G} e deci al lui Moirai")
    c.value("5.9 TimesFM nan_mask - interp", m, 1, bsi.loc[("timesfm_2p5", "nan_mask"), "diff_interp"])
    c.value("5.9 TimesFM K nan_mask", m, 2, bsi.loc[("timesfm_2p5", "nan_mask"), "ratio8"])
    c.value("5.9 Moirai K nan_mask", m, 3, bsi.loc[("moirai_2_small", "nan_mask"), "ratio8"])
    m = c.find("5.9 med3 for the reported models", rf"\(E1: Moirai {G}, TimesFM {G}; E2: {G} / {G}\)")
    for j, (mdl, cell) in enumerate([("moirai_2_small", "E1"), ("timesfm_2p5", "E1"), ("moirai_2_small", "E2"),
                                     ("timesfm_2p5", "E2")]):
        c.value(f"5.9 {mdl} {cell} seasonal_med3", m, 1 + j, xv("E", mdl, f"{cell} seasonal_med3"))
    for label, key in NAMES:
        m = c.find(f"5.9 explore table {label}", rf"^{esc(label)} \| {G} \| {G} \| {G} \| {G} / {G}$")
        for j, cell in enumerate(("E2 untreated", "E2 nan_mask", "E2 seasonal_med3")):
            c.value(f"5.9 explore {label}, {cell}", m, 1 + j, xv("E", key, cell))
        for j, day in enumerate(("Thursday", "Friday")):
            c.value(f"5.9 explore {label}, E1 med3 {day}", m, 4 + j, xv("E1 med3 by origin", key, f"E1 seasonal_med3, {day}"))
    allb = nat_b + rep_b
    sr = lambda cell, models: pd.Series([xv("E", k, cell) for k in models])
    m = c.find("5.9 explore paragraph", rf"fără remediere modelele copiază {G}–{G}\. Cu nan_mask, ecoul scade la {G}–{G} "
                                        rf"la modelele cu NaN nativ, iar cu med3 la {G}–{G} la toate cele 7\. .*?E1 e între {G} "
                                        rf"și {G} la toate modelele, față de {G} și {G} la originile de vineri")
    c.range_("5.9 explore E2 untreated, 7 TSFMs", m, 1, 2, sr("E2 untreated", allb))
    c.range_("5.9 explore E2 nan_mask, native-NaN models", m, 3, 4, sr("E2 nan_mask", nat_b))
    c.range_("5.9 explore E2 med3, 7 TSFMs", m, 5, 6, sr("E2 seasonal_med3", allb))
    day = lambda d: pd.Series([xv("E1 med3 by origin", k, f"E1 seasonal_med3, {d}") for k in allb])
    c.range_("5.9 explore E1 med3, Thursday origins, 7 TSFMs", m, 7, 8, day("Thursday"))
    c.range_("5.9 explore E1 med3, Friday origins, 7 TSFMs", m, 9, 10, day("Friday"))
    m = c.find("status pilot B", rf"^Pilot \| A .*?, B (replică|nu replică|e neconcludent) pe date reale .*?B \(evenimente "
                                 rf"recurente\): {G} din {G} modele cu NaN nativ aplicabile, {G} din {G} trec; raportul K e "
                                 rf"{G}–{G} cu nan_mask și între {G} și {G} cu interp\.$")
    if m:
        c.rows.append(("status pilot B: verdict word (1 = as the rule gives)", int(m.group(1) == want), 1, 0, "#"))
    c.count("status pilot B: applicable", m, 2, 3, n_app, len(nat_b))
    c.count("status pilot B: passing", m, 4, 5, n_pass, n_app)
    c.range_("status pilot B: K nan_mask", m, 6, 7, k_nan)
    c.range_("status pilot B: K interp", m, 8, 9, k_int)

    # [K] 6 "Stadiul ipotezelor" table
    short = [(SHORT[n], n) for n in ("chronos_bolt_base", "chronos_bolt_small", mo)]
    m = c.find("status H1", r"^H1 \| .*?\(P = 24 / 48\): "
               + ", ".join(rf"{esc(l)} {G} / {G}(?: \([^)]*\))?" for l, _ in short)
               + rf"; Chronos-2 {G} / {G}\. Chronos T5 \({G} / {G}\), TimesFM și TiRex rămân sub {G}\.")
    for j, (label, key) in enumerate(short + [("Chronos-2", "chronos_2"), ("Chronos T5", "chronos_t5_small")]):
        for i, P in enumerate((24, 48)):
            c.value(f"status H1 {label}, P = {P}", m, 2 * j + i + 1, echo(key, P)["mean"])
    below = pd.Series([echo(k, P)["mean"] for k in ("chronos_t5_small", "timesfm_2p5", "tirex") for P in (24, 48)])
    c.bound("status H1: T5, TimesFM, TiRex below the threshold (largest echo)", m, 11, below, strict=True)
    m = c.find("status H2", rf"^H2 \| .*?doar {G}% peste 0,5")
    c.value("status H2: Bolt small, burst P/2, 5σ, P = 24, frac_high", m, 1,
            g2m.loc[("chronos_bolt_small", 24, 0.5, 5, 1), "high"], 100)
    m = c.find("status H3", rf"^H3 \| .*?reduce ecoul cu {G}–{G}%, .*?\(nan_mask_center50\) cu {G}–{G}%, "
                            rf".*?\(seasonal\) ~{G}%")
    nat = [k for k in NATIVE_NAN if k != "tirex"]                      # TiRex has no valid H3 cell
    red = lambda how: h3[h3["valid"] & h3.index.get_level_values(0).isin(nat)
                         & (h3.index.get_level_values(2) == how)]["reduction"]
    c.range_("status H3 nan_mask, native-NaN models", m, 1, 2, red("nan_mask"), 100)
    c.range_("status H3 nan_mask_center50, native-NaN models", m, 3, 4, red("nan_mask_center50"), 100)
    s = red("seasonal")
    c.value("status H3 seasonal ~100% (value farthest from 1)", m, 5, s.iloc[(s - 1).abs().argmax()], 100)
    m = c.find("status H4", rf"^H4 \| .*?\(E8 ≈ 1\)\..*?\(raport {G}–{G}\); K pică în {G} din {G} celule")
    u8 = pd.Series([h4.loc[(k, P, "untreated"), "E8"] for k in tsfm for P in (24, 48)])
    c.approx("status H4: untreated E8 ≈ 1, 7 TSFMs", m, 1, u8)
    r8 = pd.Series([h4.loc[(k, P, "nan_mask"), "ratio8"] for k in NATIVE_NAN for P in (24, 48)])
    c.range_("status H4 nan_mask ratio8, native-NaN models", m, 1, 2, r8)
    kf = [h4.loc[(k, P, "nan_mask"), "K"] for k in tsfm for P in (24, 48)]
    c.count("status H4: K fails", m, 3, 4, int(sum(not x for x in kf)), len(kf))


def coverage(text, heads, covered):
    """Result-like numbers of the docx: (covered, excluded with reason, not covered)."""
    excl = []
    for pat, why in EXCLUDE:
        for m in re.finditer(pat, text):
            excl += [(m.span(g), why) for g in range(1, (m.lastindex or 0) + 1)]
    inside = lambda span, spans: any(a < span[1] and span[0] < b for a, b in spans)
    cov, ex, left = [], [], []
    for t in RESULT_TOKEN.finditer(text):
        if inside(t.span(), covered):
            cov.append(t)
            continue
        why = [w for s, w in excl if inside(t.span(), [s])]
        if why:
            ex.append((t.group(), why[0]))
        else:
            a = text.rfind("\n", 0, t.start()) + 1
            ctx = text[max(a, t.start() - 45):t.end() + 25].split("\n")[0]
            left.append((heads[text.count("\n", 0, t.start())], t.group(), ctx))
    return cov, ex, left


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/docs/POC_ecoul_anomaliilor.docx"
    text, heads = load_doc(path)
    c = Checker(text)
    checks(c)

    bad = 0
    print(f"{'check':<66} {'kind':>4} {'doc':>8} {'csv':>8} {'|Δ|':>7}")
    for item, doc, csv, tol, kind in c.rows:
        if doc is None:
            bad += 1
            print(f"{item:<66} NOT FOUND in the docx")
            continue
        flag = Checker.failed(doc, csv, tol, kind)
        bad += flag
        print(f"{item:<66} {kind:>4} {doc:>8.4f} {csv:>8.4f} {abs(doc - csv):>7.4f}{'  <-- DIFF' if flag else ''}")
    n_approx = sum(r[4] == "≈" for r in c.rows)
    print(f"\n{len(c.rows)} checks ({len(c.rows) - n_approx} on numbers of the docx, {n_approx} '≈' claims), "
          f"{bad} differences or not found")

    cov, ex, left = coverage(text, heads, c.covered)
    print(f"\nResult-like numbers in the docx: {len(cov) + len(ex) + len(left)} in total, {len(cov)} checked, "
          f"{len(ex)} design constants / thresholds, {len(left)} not covered")
    for why in dict.fromkeys(w for _, w in ex):
        print(f"  excluded ({why}): {', '.join(t for t, w in ex if w == why)}")
    if left:
        print("\nNot covered by any check:")
        for head, tok, ctx in left:
            print(f"  [{head}] {tok:<8} ...{ctx}...")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
