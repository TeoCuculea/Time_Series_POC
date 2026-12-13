"""The POC document: generated from the CSVs, every number checked (no GPU, ~4 s).

make_doc.py writes the docx into a tmp folder; scripts/check_doc_numbers.py must find 0
differences and 0 numbers not covered on it, and must catch one number changed on purpose.
The same --date gives the same bytes. Needs the figures in figures/ (rebuilt with main2, summaries): the
tests are skipped if one is missing."""

import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAKE_DOC = os.path.join(ROOT, "scripts", "make_doc.py")
CHECK = os.path.join(ROOT, "scripts", "check_doc_numbers.py")
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}     # Romanian text on a cp1252 console


def run(script, *args):
    """Run a repo script with this Python; returns (exit code, stdout)."""
    p = subprocess.run([sys.executable, script, *args], cwd=ROOT, env=ENV, capture_output=True,
                       text=True, encoding="utf-8")
    return p.returncode, p.stdout + p.stderr


@pytest.fixture(scope="module")
def docx_path(tmp_path_factory):
    """The docx generated once into a tmp folder (skip if a figure it embeds is missing)."""
    src = open(MAKE_DOC, encoding="utf-8").read()
    missing = [f for f in re.findall(r'figure\(f"\{ROOT\}/(figures/[^"]+\.png)"', src)
               if not os.path.exists(os.path.join(ROOT, f))]
    if missing:
        pytest.skip(f"figures not built: {missing}; rebuild them without GPU, from the CSVs in results/: "
                    "python echo_poc.py rebuild (or: python echo_poc.py main2 && python echo_poc.py summaries)")
    out = str(tmp_path_factory.mktemp("doc") / "poc.docx")
    code, log = run(MAKE_DOC, out)
    assert code == 0, log
    return out


def test_generated_doc_numbers_all_checked(docx_path):
    code, log = run(CHECK, docx_path)
    assert code == 0, log
    assert re.search(r"^\d+ checks .*?, 0 differences or not found$", log, re.M), log
    assert re.search(r"^Result-like numbers in the docx: .*?, 0 not covered$", log, re.M), log


def test_changed_number_is_caught(docx_path, tmp_path):
    """D in the 5.8 verdict paragraph + 0.10 -> exit code 1, and the only failing check is D."""
    from docx import Document
    doc = Document(docx_path)
    par = next(p for p in doc.paragraphs if p.text.startswith("Verdict (pre-înregistrat"))
    run_ = next(r for r in par.runs if re.search(r"D = \d,\d\d \[", r.text))
    old = re.search(r"D = (\d,\d\d) \[", run_.text).group(1)
    new = f"{float(old.replace(',', '.')) + 0.10:.2f}".replace(".", ",")
    run_.text = run_.text.replace(f"D = {old} [", f"D = {new} [", 1)
    bad = str(tmp_path / "poc_bad.docx")
    doc.save(bad)

    code, log = run(CHECK, bad)
    assert code == 1, log
    diffs = [line for line in log.splitlines() if line.endswith("<-- DIFF") or "NOT FOUND" in line]
    assert len(diffs) == 1, diffs
    assert diffs[0].startswith("5.8 D (high − low), std, D "), diffs
    assert f"{float(new.replace(',', '.')):.4f}" in diffs[0], diffs        # the changed value is named
    assert re.search(r"^\d+ checks .*?, 1 differences or not found$", log, re.M), log


def test_versioned_figures_are_the_docx_ones_and_the_examples():
    """The .gitignore exceptions under figures/ = the figures the docx embeds (6) or cites by path
    in its text (t5_samples.png) + the GPU-only examples (figures/examples/one_*.png, the SMARD example of
    scripts/plot_real_example.py) and demo figures (figures/demo/demo_*.png); every docx figure is tracked by git."""
    src = open(MAKE_DOC, encoding="utf-8").read()
    docx_figs = set(re.findall(r'(figures/[\w/]+\.png)', src))
    ignore = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read()
    kept = {line[2:] for line in ignore.splitlines() if line.startswith("!/figures/") and not line.endswith("/")}
    gpu = {"figures/examples/one_*.png", "figures/examples/real_monitoring_example.png", "figures/demo/demo_*.png",
           "figures/real/b1_false_alarm_cost.png"}           # B1: exploratory, branch explore-b1-false-alarm
    assert kept == docx_figs | gpu, kept ^ (docx_figs | gpu)
    tracked = set(subprocess.run(["git", "ls-files", "figures"], cwd=ROOT, capture_output=True, text=True,
                                 check=True).stdout.split())
    assert docx_figs <= tracked, f"not tracked: {sorted(docx_figs - tracked)}"
    assert any(f.startswith("figures/examples/one_") for f in tracked)


def test_same_date_gives_the_same_bytes(docx_path, tmp_path):
    """Two runs of make_doc.py with the same --date give the same docx byte for byte; the zip time stamps
    and created / modified in docProps/core.xml are that date (00:00 UTC)."""
    import time
    import zipfile
    outs = []
    for i in range(2):
        out = str(tmp_path / f"poc_{i}.docx")
        code, log = run(MAKE_DOC, out, "--date", "2026-11-22")
        assert code == 0, log
        outs.append(open(out, "rb").read())
        time.sleep(2.1)                         # zip time stamps have a 2 s resolution
    assert outs[0] == outs[1]
    with zipfile.ZipFile(tmp_path / "poc_0.docx") as z:
        assert {i.date_time for i in z.infolist()} == {(2026, 11, 22, 0, 0, 0)}
        core = z.read("docProps/core.xml").decode()
    assert core.count(">2026-11-22T00:00:00Z<") == 2, core
