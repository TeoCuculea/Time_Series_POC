"""Balanced brackets and quotes, (), [] and „”, in every text the reader sees (13 Dec 2026, after the verdict box
of figures/real/real_B.png lost its ")"):

  - the docx: every paragraph (captions included) and every table cell of docs/POC_ecoul_anomaliilor.docx;
  - the figures: every text of every figure the plot functions save (titles, boxes, labels, legends, ticks),
    collected while main2, exceed, summaries and explain redraw them in a tmp copy (marked slow, ~1.5 min),
    plus the demo figures (baselines for the models) and one example of plot (seasonal naive);
  - the verdict box of real_B.png, built from the committed verdict (fast, no data needed).

Half-open intervals written by pandas ("(0.5, 0.75]") are not brackets to balance.

Run from the repo root:  python -m pytest -q tests/test_doc_text.py
"""

import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCX = os.path.join(ROOT, "docs", "POC_ecoul_anomaliilor.docx")
PAIRS = {")": "(", "]": "[", "”": "„"}           # 3 pairs: (), [], „”
INTERVAL = re.compile(r"[(\[]\s*[-−]?[\d.,]+\s*,\s*[-−]?[\d.,]+\s*[)\]]")   # (a, b] / [a, b) / (a, b)


def unbalanced(text):
    """None if every (, [ and „ closes in order with ), ] and ”; else a short description."""
    stack = []
    for i, ch in enumerate(INTERVAL.sub("", text)):
        if ch in PAIRS.values():
            stack.append(ch)
        elif ch in PAIRS:
            if not stack or stack[-1] != PAIRS[ch]:
                return f"{ch!r} without its opening at {i}"
            stack.pop()
    return f"{''.join(stack)!r} not closed" if stack else None


def test_the_check_itself():
    assert unbalanced("a (b [c] „d”) e") is None
    assert unbalanced("bins (0.5, 0.75] and [1, 2)") is None
    assert unbalanced("5 pass (i) and (ii") == "'(' not closed"
    assert unbalanced("a ) b") is not None and unbalanced("„a (b” c)") is not None


def docx_texts(path=DOCX):
    """Every paragraph and every table cell of the docx, in order: (where, text)."""
    from docx import Document
    d = Document(path)
    out = [(f"paragraph {i}", p.text) for i, p in enumerate(d.paragraphs)]
    for t, table in enumerate(d.tables):
        for r, row in enumerate(table.rows):
            out += [(f"table {t}, row {r}, cell {c}", cell.text) for c, cell in enumerate(row.cells)]
    return out


def test_docx_text_is_balanced():
    bad = [(where, msg, text[:120]) for where, text in docx_texts() if (msg := unbalanced(text))]
    assert not bad, bad


def test_real_B_verdict_box_is_balanced():
    """The box of real_B.png from the committed verdict keeps "(ii)" and what follows it."""
    import pandas as pd
    from echo.real import real_B_caption, real_B_verdict
    _, text = real_B_verdict(pd.read_csv(os.path.join(ROOT, "results", "real", "real_B_summary.csv")))
    box = real_B_caption(text)
    assert unbalanced(box) is None and "(ii), " in box and box.endswith("fail")
    assert unbalanced(real_B_caption("B REPLICATES: 5 of 5 applicable (E8 untreated >= 0.5), 4 pass (i) and (ii), "
                                     "1 fail")) is None


@pytest.fixture(scope="module")
def figure_texts(tmp_path_factory):
    """[(figure path, text)] of every figure saved while the figures are redrawn in a tmp copy."""
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.figure import Figure
    from matplotlib.text import Text
    from test_outputs_unchanged import make_copy
    import echo.cli as cli
    from echo.baselines import batchify, seasonal_naive
    from echo.demo import run_demo
    from echo.plots import plot_one
    from echo.recurrence import h4_baselines

    copy = make_copy(tmp_path_factory.mktemp("figtext"))
    texts, orig = [], Figure.savefig

    def recording_savefig(self, fname, *a, **k):
        out = orig(self, fname, *a, **k)            # drawn first, so the tick labels exist
        texts.extend((str(fname), t.get_text()) for t in self.findobj(Text) if t.get_text())
        return out

    mp = pytest.MonkeyPatch()
    mp.setattr(Figure, "savefig", recording_savefig)
    mp.setenv("ECHO_RAW_ONLY", "0")
    mp.chdir(copy)
    try:
        for argv in (["main2"], ["exceed"], ["summaries"], ["explain"]):
            with pytest.raises(SystemExit):
                cli.main(argv)
        b = h4_baselines(24)
        run_demo({"seasonal_naive": b["seasonal_naive"], "seasonal_mean": b["seasonal_mean"]},
                 out_dir=str(copy / "demo"))
        plot_one(batchify(seasonal_naive, 24), "seasonal_naive", kind="burst", burst_len=12, offset=5,
                 out=str(copy / "one.png"))
    finally:
        mp.undo()
    return texts


@pytest.mark.slow
def test_figure_texts_are_balanced(figure_texts):
    figs = {f for f, _ in figure_texts}
    assert len(figs) >= 20, sorted(figs)                    # main2 alone draws 8
    assert any("real_B" in f for f in figs) or not os.path.exists(os.path.join(ROOT, "data", "real",
                                                                                 "smard_410_DE.csv"))
    bad = sorted({(os.path.basename(f), msg, t[:120]) for f, t in figure_texts if (msg := unbalanced(t))})
    assert not bad, bad
