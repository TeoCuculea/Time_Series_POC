"""The CSVs the CPU commands produce are the ones in git, byte for byte (no GPU; ~5 min, marked slow).

Each test copies the code of the working tree (echo/, echo_poc.py) and the results/ of the git
index into a tmp folder, runs the commands there and compares every CSV with the index version
(line endings normalized: git stores LF, pandas writes CRLF on Windows). The results/ of the
repo are never touched. No CSV holds a run date, so no column is left out of the comparison.

  - test_cpu_rebuild_identical: --concat-grid2, --main2, --exceed, --parrotcorr and
    --summaries (no suffix, _moirai, _t5) -> every CSV of results/ equal to git;
  - test_docx_figures_identical: the 7 versioned docx figures (6 embedded, 1 cited) redrawn by that rebuild equal git;
  - test_*_gate_baselines: --h4, --realA, --realB with the baselines only (the gates on CPU)
    -> the baseline rows of h4.csv / real_A.csv / real_B.csv equal the same rows in git, the
    pilot windows equal, every gate check passes;
  - test_grid2_baselines: --grid2 without a TSFM -> the baseline rows of grid2.csv equal git;
  - test_fake_model_full_paths: a deterministic NaN-aware fake model through --h4 and --realB
    with the full write paths (its own file, seen by the gate and the summary).

--realA / --realB need the SMARD CSVs (data/real/, not in git): those tests are skipped
without them, and the pilot reports are then not rebuilt by --summaries."""

import glob
import os
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg", "ECHO_RAW_ONLY": "0"}
HAS_REAL = bool(glob.glob(os.path.join(ROOT, "data", "real", "smard_410_*.csv")))
NO_REAL = "data/real/smard_410_*.csv missing (not in git): python scripts/fetch_smard.py"

pytestmark = pytest.mark.slow


def git_index_results():
    """{path: text with LF} of the CSVs under results/ in the git index."""
    paths = subprocess.run(["git", "ls-files", "results"], cwd=ROOT, capture_output=True, text=True,
                           check=True).stdout.split()
    return {p: subprocess.run(["git", "show", f":{p}"], cwd=ROOT, capture_output=True, check=True)
            .stdout.decode("utf-8").replace("\r\n", "\n") for p in paths if p.endswith(".csv")}


@pytest.fixture(scope="module")
def ref():
    return git_index_results()


@pytest.fixture
def copy(tmp_path):
    """tmp copy: working-tree code + index results/ + data/real/*.csv (if present)."""
    return make_copy(tmp_path)


def make_copy(tmp_path):
    """Fill tmp_path: working-tree code + index results/ + data/real/*.csv (if present)."""
    shutil.copytree(os.path.join(ROOT, "echo"), tmp_path / "echo",
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(os.path.join(ROOT, "echo_poc.py"), tmp_path)
    subprocess.run(["git", "checkout-index", f"--prefix={tmp_path.as_posix()}/", "--",
                    *subprocess.run(["git", "ls-files", "results"], cwd=ROOT, capture_output=True,
                                    text=True, check=True).stdout.split()], cwd=ROOT, check=True)
    if HAS_REAL:
        os.makedirs(tmp_path / "data" / "real")
        for f in glob.glob(os.path.join(ROOT, "data", "real", "smard_410_*.csv")):
            shutil.copy(f, tmp_path / "data" / "real")
    return tmp_path


def run(cwd, *args):
    """python echo_poc.py <args> in cwd; asserts exit code 0."""
    p = subprocess.run([sys.executable, "echo_poc.py", *args], cwd=cwd, env=ENV, capture_output=True,
                       text=True, encoding="utf-8")
    assert p.returncode == 0, f"{' '.join(args)}:\n{p.stdout[-3000:]}\n{p.stderr[-3000:]}"
    return p.stdout


def text(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read().replace("\r\n", "\n")


BASE = {"seasonal_naive", "seasonal_mean", "seasonal_median", "context_parrot", "parrot_fullP"}


def lines_of(csv_text, models):
    """Header + the rows whose 'model' column is in models, in file order (text, unparsed)."""
    lines = csv_text.rstrip("\n").split("\n")
    col = lines[0].split(",").index("model")
    return [lines[0]] + [ln for ln in lines[1:] if ln.split(",")[col] in models]


@pytest.fixture(scope="module")
def rebuilt(tmp_path_factory):
    """A tmp copy after the CPU rebuild: --concat-grid2, --main2, --exceed, --parrotcorr,
    --summaries (no suffix, _moirai, _t5)."""
    copy = make_copy(tmp_path_factory.mktemp("rebuilt"))
    run(copy, "--concat-grid2")
    par = subprocess.Popen([sys.executable, "echo_poc.py", "--parrotcorr"], cwd=copy, env=ENV,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)   # 80 s: alongside the rest
    for args in (["--main2"], ["--exceed"], ["--summaries"], ["--summaries", "--suffix", "_moirai"],
                 ["--summaries", "--suffix", "_t5"]):
        run(copy, *args)
    assert par.wait() == 0, par.stderr.read().decode("utf-8", "replace")
    return copy


def test_cpu_rebuild_identical(rebuilt, ref):
    produced = sorted(os.path.relpath(f, rebuilt).replace("\\", "/")
                      for f in glob.glob(str(rebuilt / "results" / "**" / "*.csv"), recursive=True))
    assert sorted(ref) == produced, "a CSV appeared or disappeared"
    diff = [p for p in produced if text(rebuilt / p) != ref[p]]
    assert not diff, f"differ from git: {diff}"


def test_docx_figures_identical(rebuilt):
    """The versioned figures that the CPU rebuild draws (the 7 the docx embeds or cites) equal git, byte for
    byte (save_fig writes fixed metadata); the GPU-only examples are not redrawn here."""
    tracked = subprocess.run(["git", "ls-files", "figures"], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout.split()
    docx = [f for f in tracked if not f.startswith("figures/examples/")]
    assert len(docx) == 7, docx
    diff = [f for f in docx if (rebuilt / f).read_bytes() != subprocess.run(
        ["git", "show", f":{f}"], cwd=ROOT, capture_output=True, check=True).stdout]
    assert not diff, f"redrawn figures differ from git: {diff}"


def test_h4_gate_baselines(copy, ref):
    out = run(copy, "--h4")
    base = {"seasonal_naive", "seasonal_mean", "seasonal_median", "context_parrot", "parrot_fullP"}
    assert lines_of(text(copy / "results/h4/h4.csv"), base) == lines_of(ref["results/h4/h4.csv"], base)
    gate = pd.read_csv(copy / "results/h4/h4_gate.csv")
    assert gate.ok.all(), out
    # every check of this gate is also in the git gate, with the same detail
    git_gate = set(ref["results/h4/h4_gate.csv"].split("\n"))
    assert set(text(copy / "results/h4/h4_gate.csv").rstrip("\n").split("\n")) <= git_gate


@pytest.mark.skipif(not HAS_REAL, reason=NO_REAL)
def test_realA_gate_baselines(copy, ref):
    out = run(copy, "--realA")
    base = {"seasonal_naive", "seasonal_mean", "seasonal_median", "context_parrot", "parrot_fullP"}
    assert text(copy / "results/real/real_windows.csv") == ref["results/real/real_windows.csv"]
    assert lines_of(text(copy / "results/real/real_A.csv"), base) == lines_of(ref["results/real/real_A.csv"], base)
    assert pd.read_csv(copy / "results/real/real_A_gate.csv").ok.all(), out


@pytest.mark.skipif(not HAS_REAL, reason=NO_REAL)
def test_realB_gate_baselines(copy, ref):
    out = run(copy, "--realB")
    base = {"seasonal_naive", "seasonal_mean", "seasonal_median", "context_parrot", "parrot_fullP"}
    assert lines_of(text(copy / "results/real/real_B.csv"), base) == lines_of(ref["results/real/real_B.csv"], base)
    assert pd.read_csv(copy / "results/real/real_B_gate.csv").ok.all(), out


def test_grid2_baselines(copy, ref):
    """--grid2 on CPU (baselines only, 100 series): their rows of grid2.csv, text for text."""
    run(copy, "--grid2", "--n", "100")
    assert lines_of(text(copy / "results/grid/grid2.csv"), BASE) == lines_of(ref["results/grid/grid2.csv"], BASE)


def fake_nan_model(batch_ctx, h):
    """Deterministic, NaN-aware: per-phase nanmean of the context periods (P = h), ± 1 as q0.1 / q0.9."""
    out = []
    for c in np.asarray(batch_ctx, float):
        n = len(c) // h
        prof = np.nanmean(c[-n * h:].reshape(n, h), axis=0)
        out.append(np.stack([prof - 1, prof, prof + 1], axis=-1))
    return np.array(out)                                       # (batch, h, 3)


def test_fake_model_full_paths(copy, monkeypatch):
    """--h4 and --realB with a fake TSFM: its own file, then the gate / summary see it."""
    import echo.cli as cli
    monkeypatch.setattr(cli, "TSFM_MODELS", {**cli.TSFM_MODELS, "fake": ("fake_nan", lambda: fake_nan_model)})
    monkeypatch.setenv("MPLBACKEND", "Agg")
    monkeypatch.setenv("ECHO_RAW_ONLY", "0")
    monkeypatch.chdir(copy)
    with pytest.raises(SystemExit):
        cli.main(["--h4", "--tsfm", "fake", "--suffix", "_fake", "--n", "10"])
    rows = pd.read_csv("results/h4/h4_fake.csv")
    assert set(rows.model) == {"fake_nan"} and rows.series.nunique() == 10
    assert not rows.echo.isna().any()
    assert "fake_nan" in set(pd.read_csv("results/h4/h4_summary.csv").model)
    assert pd.read_csv("results/h4/h4_gate.csv").ok.all()
    if not HAS_REAL:
        pytest.skip(f"--realB part: {NO_REAL}")
    with pytest.raises(SystemExit):
        cli.main(["--realB", "--tsfm", "fake", "--suffix", "_fake"])
    rows = pd.read_csv("results/real/real_B_fake.csv")
    assert set(rows.model) == {"fake_nan"} and not rows.echo.isna().any()
    assert "fake_nan" in set(pd.read_csv("results/real/real_B_summary.csv").model)
    assert "fake_nan" in set(pd.read_csv("results/real/real_B_explore.csv").model)
