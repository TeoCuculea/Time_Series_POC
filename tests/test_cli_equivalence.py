"""Characterization of the command line (no GPU, no model, no file written to the repo).

Every command of docs/COMMANDS.md (old form) runs through echo.cli.main with the experiment functions,
the model loaders, the figures and pandas' CSV reading / writing replaced by recorders.
What gets recorded, in order: which function is called, with which arguments, and which CSV
paths are read / written. The record is compared with tests/data/cli_calls.json, written once
from the code before the restructuring (steps 1–3b of the reorganization must keep it, except
for the result paths of step 1 and the per-model files of step 3b c: one CSV per model, no
concat-grid2, --suffix / --out ignored).

The commands run in a tmp folder holding empty stand-ins for the files of results/ that git
tracks (+ data/real/smard_410_<region>.csv), so every "if os.path.exists" branch is taken as on
a machine with all results.

Rewrite the reference (only after a change of the CLI that is meant to change it):
    ECHO_UPDATE_CLI_CALLS=1 python -m pytest tests/test_cli_equivalence.py
"""

import inspect
import json
import os
import subprocess

import numpy as np
import pandas as pd
import pytest

import echo.cli as cli
import echo.explore_t5 as explore_t5
import echo.plots as plots
import echo.real as real

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, "tests", "data", "cli_calls.json")
UPDATE = os.environ.get("ECHO_UPDATE_CLI_CALLS") == "1"

# The commands of docs/COMMANDS.md in the old form (+ the default run without a command): (id, argv), 29 invocations
COMMANDS = [
    ("default", []),
    ("plot", ["--plot", "--chronos", "small", "--kind", "burst", "--len", "0.5", "--period", "48"]),
    ("grid2", ["--grid2", "--tsfm", "--n", "100"]),
    ("main2", ["--main2"]),
    ("persist", ["--persist", "--tsfm"]),
    ("persist-moirai", ["--persist", "--tsfm", "moirai", "--suffix", "_moirai"]),
    ("h3", ["--h3", "--tsfm"]),
    ("maskcost", ["--maskcost", "--tsfm"]),
    ("t5-seeds", ["--t5-seeds", "--seeds", "0,1,2"]),
    ("t5-samples", ["--t5-samples"]),
    ("exceed", ["--exceed"]),
    ("plaus", ["--plaus", "--tsfm"]),
    ("explain", ["--explain", "--tsfm", "small,tirex"]),
    ("explain-moirai", ["--explain", "--tsfm", "moirai", "--suffix", "_moirai"]),
    ("h4-gate", ["--h4"]),
    ("h4", ["--h4", "--tsfm", "small,base,c2,timesfm,tirex,t5"]),
    ("h4-moirai", ["--h4", "--tsfm", "moirai", "--suffix", "_moirai"]),
    ("h4-interp", ["--h4-interp", "--tsfm", "small,base,c2,tirex,t5"]),
    ("realA-gate", ["--realA"]),
    ("realA", ["--realA", "--tsfm", "small,base,c2,timesfm,tirex,t5"]),
    ("realA-moirai", ["--realA", "--tsfm", "moirai", "--suffix", "_moirai"]),
    ("parrotcorr", ["--parrotcorr"]),
    ("realB-gate", ["--realB"]),
    ("realB", ["--realB", "--tsfm", "small,base,c2,timesfm,tirex,t5"]),
    ("realB-moirai", ["--realB", "--tsfm", "moirai", "--suffix", "_moirai"]),
    ("summaries", ["--summaries"]),
    ("summaries-moirai", ["--summaries", "--suffix", "_moirai"]),
    ("summaries-t5", ["--summaries", "--suffix", "_t5"]),
    ("grid2-moirai", ["--grid2", "--tsfm", "moirai", "--out", "results/grid/grid2_moirai.csv"]),
]


class FakeModel:
    """Stands in for a loaded TSFM; never called (the experiment functions are recorders)."""

    def __init__(self, name):
        self.name = name

    def __call__(self, batch_ctx, h):
        raise AssertionError("a recorded command must not run a model")

    def samples(self, batch_ctx, h):
        raise AssertionError("a recorded command must not run a model")


class AllKeys(dict):
    """load_explain stand-in: every forecast 'exists', so both explain figures are drawn."""

    def __contains__(self, key):
        return True


def dummy():
    """One-row frame with every column the CLI reads from a result (gate, summary, windows)."""
    return pd.DataFrame({"model": ["m"], "period": [24], "check": ["c"], "ok": [True], "detail": ["d"],
                         "reasons": [""], "region": ["DE"], "origin": ["2026-01-01"], "month": [1],
                         "week": [1], "i0": [0], **{c: [0.0] for c in ("E1", "E1_lo", "E1_hi", "E8", "ratio8",
                                                                         "ratio8_lo", "ratio8_hi")}})


def ser(x, root):
    """JSON-safe, machine-independent form of an argument."""
    if isinstance(x, FakeModel):
        return f"<model {x.name}>"
    if inspect.ismethod(x) and isinstance(x.__self__, FakeModel):
        return f"<model {x.__self__.name}.{x.__name__}>"
    if isinstance(x, pd.DataFrame):
        return "<DataFrame>"
    if isinstance(x, np.ndarray):
        return f"<ndarray {list(x.shape)}>"
    if callable(x):
        return "<fn>"
    if isinstance(x, dict):
        return {str(k): ser(v, root) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [ser(v, root) for v in x]
    if isinstance(x, str):
        return x.replace(root, "<tmp>").replace("\\", "/")
    if isinstance(x, (bool, int, float)) or x is None:
        return x
    if isinstance(x, (np.integer, np.floating)):
        return x.item()
    return repr(x)


# Recorded functions and what they return: (module, name) -> factory of the return value
RETURNS = {
    # echo.cli namespace (imported there at module level)
    (cli, "make_chronos"): lambda model_id, *a, **k: FakeModel(model_id),
    (cli, "run"): lambda *a, **k: [{"model": "m"}],
    (cli, "summarize"): lambda *a, **k: dummy(),
    (cli, "seed_runs"): lambda *a, **k: [{"model": "m"}],
    (cli, "seed_spread"): lambda *a, **k: ({"mean_halfrange": 0.0, "series_sd": 0.0}, dummy()),
    (cli, "add_exceedance"): lambda *a, **k: dummy(),
    (cli, "read_grid2"): lambda *a, **k: dummy(),
    (cli, "parrot_agreement"): lambda *a, **k: dummy(),
    (cli, "persistence_test"): lambda *a, **k: ([{"model": "m"}], [{"model": "m"}]),
    (cli, "patch_test"): lambda *a, **k: [{"model": "m"}],
    (cli, "h3_summary"): lambda *a, **k: dummy(),
    (cli, "h3_test"): lambda *a, **k: [{"model": "m"}],
    (cli, "mask_cost_test"): lambda *a, **k: [{"model": "m"}],
    (cli, "explore_interp_summary"): lambda *a, **k: dummy(),
    (cli, "h4_gate"): lambda *a, **k: [("c", True, "d")],
    (cli, "h4_summary"): lambda *a, **k: dummy(),
    (cli, "h4_test"): lambda *a, **k: [{"model": "m"}],
    (cli, "h4_verdict"): lambda *a, **k: ("verdict", None),
    (cli, "plausibility_summary"): lambda *a, **k: (dummy(), dummy()),
    (cli, "plausibility_test"): lambda *a, **k: [{"model": "m"}],
    (cli, "position_r2"): lambda *a, **k: dummy(),
    (cli, "plausibility_rule"): lambda *a, **k: dummy(),
    (cli, "upward_rows"): lambda *a, **k: dummy(),
    (cli, "explain_forecasts"): lambda *a, **k: None,
    (cli, "load_explain"): lambda *a, **k: AllKeys(),
    (cli, "typical_seed"): lambda *a, **k: 7,
    (cli, "typical_seed_gap"): lambda *a, **k: 21,
    (cli, "plot_by_length"): lambda *a, **k: ("fig.png", dummy()),
    (cli, "plot_one"): lambda *a, **k: ("fig.png", 0.0, 0.0, 0.0),
    (cli, "plot_plausibility"): lambda *a, **k: ("fig1.png", "fig2.png"),
    (cli, "plot_dose_abs"): lambda *a, **k: ("fig.png", None),
    **{(cli, n): (lambda *a, **k: "fig.png") for n in (
        "plot_exceed", "plot_explain_echo", "plot_explain_gap", "plot_h3", "plot_persistence",
        "plot_h4", "plot_t5_samples")},
    # imported inside main() / the report functions
    (plots, "plot_real_vs_synth"): lambda *a, **k: "fig.png",
    (plots, "plot_real_B"): lambda *a, **k: "fig.png",
    (real, "load_region"): lambda *a, **k: dummy(),
    (real, "candidate_windows"): lambda *a, **k: dummy(),
    (real, "select_windows"): lambda *a, **k: dummy(),
    (real, "window_arrays"): lambda *a, **k: (np.zeros((1, 192)), np.zeros((1, 24))),
    (real, "real_A_rows"): lambda *a, **k: [{"model": "m"}],
    (real, "real_A_gate"): lambda *a, **k: [("c", True, "d")],
    (real, "real_A_summary"): lambda *a, **k: dummy(),
    (real, "real_A_verdict"): lambda *a, **k: (dummy(), "verdict", {"D": 0.0}),
    (real, "threshold_sensitivity"): lambda *a, **k: dummy(),
    (real, "real_B_rows"): lambda *a, **k: [{"model": "m"}],
    (real, "real_B_gate"): lambda *a, **k: dummy(),
    (real, "real_B_nan_deviation"): lambda *a, **k: dummy(),
    (real, "real_B_summary"): lambda *a, **k: dummy(),
    (real, "real_B_verdict"): lambda *a, **k: (dummy(), "B: a (E8 x), b"),
    (real, "real_B_explore"): lambda *a, **k: dummy(),
    (explore_t5, "t5_samples_test"): lambda *a, **k: ([{"model": "m"}], {}),
    (explore_t5, "t5_samples_summary"): lambda *a, **k: dummy(),
    (explore_t5, "save_show"): lambda *a, **k: None,
    (explore_t5, "load_show"): lambda *a, **k: {},
}


def stand_ins(tmp):
    """Empty files at the paths git tracks under results/, + the real-data CSVs."""
    paths = subprocess.run(["git", "ls-files", "results"], cwd=ROOT, capture_output=True, text=True,
                           check=True).stdout.split()
    paths += [f"data/real/smard_410_{r}.csv" for r in real.REGIONS]
    for p in paths:
        os.makedirs(os.path.join(tmp, os.path.dirname(p)), exist_ok=True)
        open(os.path.join(tmp, p), "w").close()


def record(argv, monkeypatch, tmp_path, raw=False, want_exit=0):
    """Run main(argv) with the recorders; returns the list of [function, args, kwargs].
    raw=True: as if run from .venv-moirai (ECHO_RAW_ONLY=1); want_exit: the expected exit code."""
    calls = []
    monkeypatch.setenv("ECHO_RAW_ONLY", "1" if raw else "0")
    root = str(tmp_path)

    def recorder(label, make):
        def f(*a, **k):
            calls.append([label, ser(list(a), root), ser(k, root)])
            return make(*a, **k)
        return f

    for (mod, name), make in RETURNS.items():
        monkeypatch.setattr(mod, name, recorder(f"{mod.__name__.split('.')[-1]}.{name}", make))
    monkeypatch.setattr(cli, "TSFM_MODELS", {key: (name, recorder(f"load {key}", lambda name=name: FakeModel(name)))
                                             for key, (name, _) in cli.TSFM_MODELS.items()})
    monkeypatch.setattr(pd, "read_csv", recorder("pd.read_csv", lambda *a, **k: dummy()))
    monkeypatch.setattr(pd.DataFrame, "to_csv", lambda self, path=None, *a, **k: calls.append(
        ["DataFrame.to_csv", ser([path], root), ser(k, root)]))
    stand_ins(root)
    monkeypatch.chdir(tmp_path)
    code = 0
    try:
        cli.main(argv)
    except SystemExit as e:
        code = e.code or 0
    assert code == want_exit, f"exit code {code}, expected {want_exit}"
    return calls


@pytest.fixture(scope="module")
def reference():
    if UPDATE or not os.path.exists(REF):
        return None
    with open(REF, encoding="utf-8") as f:
        return json.load(f)


_new = {}


@pytest.mark.parametrize("cid,argv", COMMANDS, ids=[c for c, _ in COMMANDS])
def test_cli_calls_unchanged(cid, argv, reference, monkeypatch, tmp_path, capsys):
    calls = record(argv, monkeypatch, tmp_path)
    assert calls, f"{cid}: no function recorded"
    if reference is None:                     # writing the reference (ECHO_UPDATE_CLI_CALLS=1)
        _new[cid] = {"argv": argv, "calls": calls}
        if len(_new) == len(COMMANDS):
            os.makedirs(os.path.dirname(REF), exist_ok=True)
            with open(REF, "w", encoding="utf-8") as f:
                json.dump(_new, f, indent=1, ensure_ascii=False)
        pytest.skip(f"reference written: {REF}" if UPDATE else
                    f"no reference yet: {REF} (ECHO_UPDATE_CLI_CALLS=1 python -m pytest {__file__})")
    assert cid in reference, f"{cid} missing from {REF}"
    assert reference[cid]["argv"] == argv
    want = reference[cid]["calls"]
    for i, (got, exp) in enumerate(zip(calls, want)):
        assert got == exp, f"{cid}: call {i} differs\n got: {got}\nwant: {exp}"
    assert len(calls) == len(want), f"{cid}: {len(calls)} calls, reference {len(want)}"


# The same invocations in the new form (python echo_poc.py <subcommand> ...), written by hand
NEW_FORM = {
    "default": ["baselines"],
    "plot": ["plot", "--chronos", "small", "--kind", "burst", "--len", "0.5", "--period", "48"],
    "grid2": ["grid2", "--tsfm", "--n", "100"],
    "main2": ["main2"],
    "persist": ["persist", "--tsfm"],
    "persist-moirai": ["persist", "--tsfm", "moirai", "--suffix", "_moirai"],
    "h3": ["h3", "--tsfm"],
    "maskcost": ["maskcost", "--tsfm"],
    "t5-seeds": ["t5-seeds", "--seeds", "0,1,2"],
    "t5-samples": ["t5-samples"],
    "exceed": ["exceed"],
    "plaus": ["plaus", "--tsfm"],
    "explain": ["explain", "--tsfm", "small,tirex"],
    "explain-moirai": ["explain", "--tsfm", "moirai", "--suffix", "_moirai"],
    "h4-gate": ["h4"],
    "h4": ["h4", "--tsfm", "small,base,c2,timesfm,tirex,t5"],
    "h4-moirai": ["h4", "--tsfm", "moirai", "--suffix", "_moirai"],
    "h4-interp": ["h4-interp", "--tsfm", "small,base,c2,tirex,t5"],
    "realA-gate": ["real-a"],
    "realA": ["real-a", "--tsfm", "small,base,c2,timesfm,tirex,t5"],
    "realA-moirai": ["real-a", "--tsfm", "moirai", "--suffix", "_moirai"],
    "parrotcorr": ["parrotcorr"],
    "realB-gate": ["real-b"],
    "realB": ["real-b", "--tsfm", "small,base,c2,timesfm,tirex,t5"],
    "realB-moirai": ["real-b", "--tsfm", "moirai", "--suffix", "_moirai"],
    "summaries": ["summaries"],
    "summaries-moirai": ["summaries", "--suffix", "_moirai"],
    "summaries-t5": ["summaries", "--suffix", "_t5"],
    "grid2-moirai": ["grid2", "--tsfm", "moirai", "--out", "results/grid/grid2_moirai.csv"],
}


@pytest.mark.parametrize("cid", list(NEW_FORM))
def test_new_form_gives_the_same_calls(cid, reference, monkeypatch, tmp_path, capsys):
    """The new form of each command records exactly the calls of its old form (the reference);
    the old form prints this new form."""
    if reference is None:
        pytest.skip("no reference yet")
    assert record(NEW_FORM[cid], monkeypatch, tmp_path) == reference[cid]["calls"]
    old = dict(COMMANDS)[cid]
    assert cli.to_new_form(old, cli.old_parser().parse_args(old)) == " ".join(NEW_FORM[cid])


def test_every_command_is_documented_and_covered():
    """docs/COMMANDS.md lists every subcommand with its old flag; every subcommand but rebuild and demo
    (no old form; demo: tests/test_demo.py) is covered by NEW_FORM, every old flag by COMMANDS."""
    import re
    text = open(os.path.join(ROOT, "docs", "COMMANDS.md"), encoding="utf-8").read()
    rows = [line for line in text.splitlines() if re.match(r"\| `[a-z]", line)]
    documented = {re.match(r"\| `([a-z0-9-]+)", line).group(1) for line in rows}
    assert documented == set(cli.SUBCOMMANDS), documented ^ set(cli.SUBCOMMANDS)
    for flag in cli.OLD_FLAGS.values():
        assert f"`{flag}" in text, f"old flag {flag} not in docs/COMMANDS.md"
    assert {f[0] for f in NEW_FORM.values()} == set(cli.SUBCOMMANDS) - {"rebuild", "demo"}
    assert set(cli.OLD_FLAGS.values()) <= {a for _, argv in COMMANDS for a in argv}


def test_rebuild_runs_the_chain_in_order_and_stops_at_the_first_error(capsys):
    """rebuild: main2, summaries, make_doc, check_doc_numbers, pytest; a failing step stops it."""
    seen = []
    assert cli.rebuild(run=lambda cmd: seen.append(cmd[1:]) or 0) == 0
    assert seen == [args for _, args in cli.REBUILD_STEPS]
    assert "rebuild: OK" in capsys.readouterr().out
    seen.clear()
    assert cli.rebuild(fast=True, run=lambda cmd: seen.append(cmd[1:]) or (3 if "make_doc" in cmd[1] else 0)) == 3
    assert [s[-1] for s in seen] == ["main2", "summaries", "scripts/make_doc.py"]
    out = capsys.readouterr().out
    assert "rebuild: FAILED at make_doc" in out and out.count("not run") == 2
    assert cli.rebuild(fast=True, run=lambda cmd: seen.append(cmd) or 0) == 0
    assert seen[-1][-2:] == ["-m", "not slow"]


# ---------------------------------------------------------------- run from .venv-moirai: raw CSV only
# Summaries, gates, verdicts and exploratory tables are written only from .venv
RAW_RUNS = [
    ["--h4", "--tsfm", "moirai", "--suffix", "_moirai"],
    ["--realA", "--tsfm", "moirai", "--suffix", "_moirai"],
    ["--realB", "--tsfm", "moirai", "--suffix", "_moirai"],
    ["--h3", "--tsfm", "moirai", "--suffix", "_moirai"],
    ["--plaus", "--tsfm", "moirai", "--suffix", "_moirai"],
    ["--persist", "--tsfm", "moirai", "--suffix", "_moirai"],
    ["--maskcost", "--tsfm", "moirai", "--suffix", "_moirai"],
    ["--h4-interp", "--tsfm", "moirai"],
    ["--grid2", "--tsfm", "moirai", "--out", "results/grid/grid2_moirai.csv"],
]
# a per-model file (never baselines.csv) or the pilot windows
RAW_FILE = r"results/\w+/\w+/(?!baselines\.csv)\w+\.csv|results/real/real_windows\.csv"
DERIVED = ("gate", "summary", "verdict", "explore", "report", "position_r2", "deviation", "plausibility_rule",
           "threshold")


@pytest.mark.parametrize("argv", RAW_RUNS, ids=[" ".join(a[:3]) for a in RAW_RUNS])
def test_moirai_venv_writes_raw_csv_only(argv, monkeypatch, tmp_path, capsys):
    import re
    calls = record(argv, monkeypatch, tmp_path, raw=True)
    written = [c[1][0] for c in calls if c[0] == "DataFrame.to_csv"]
    assert written and all(re.fullmatch(RAW_FILE, w) for w in written), written
    assert not [c[0] for c in calls if any(d in c[0] for d in DERIVED)]
    assert cli.RAW_ONLY_MSG in capsys.readouterr().out


@pytest.mark.parametrize("flag", ["--summaries", "--main2", "--exceed", "--parrotcorr", "rebuild"])
def test_moirai_venv_refuses_summary_commands(flag, monkeypatch, tmp_path, capsys):
    calls = record([flag], monkeypatch, tmp_path, raw=True, want_exit=1)
    assert not [c for c in calls if c[0] == "DataFrame.to_csv"]
    assert cli.RAW_ONLY_MSG in capsys.readouterr().out


def test_raw_only_follows_the_interpreter(monkeypatch):
    monkeypatch.delenv("ECHO_RAW_ONLY", raising=False)
    monkeypatch.setattr(cli.sys, "prefix", os.path.join(ROOT, ".venv-moirai"))
    assert cli.raw_only()
    monkeypatch.setattr(cli.sys, "prefix", os.path.join(ROOT, ".venv"))
    assert not cli.raw_only()


# ---------------------------------------------------------------- removed / no-op options (step 3b c)
@pytest.mark.parametrize("argv", [["--concat-grid2"], ["concat-grid2"]])
def test_concat_grid2_was_removed(argv, monkeypatch, tmp_path, capsys):
    calls = record(argv, monkeypatch, tmp_path, want_exit=1)
    assert not calls and cli.CONCAT_MSG in capsys.readouterr().out


def test_suffix_and_out_are_ignored_with_a_message(monkeypatch, tmp_path, capsys):
    """--suffix / --out print their message and change nothing: the same calls as without them."""
    with_opts = record(["h4", "--tsfm", "moirai", "--suffix", "_moirai"], monkeypatch, tmp_path)
    out = capsys.readouterr().out
    assert cli.SUFFIX_MSG in out
    assert with_opts == record(["h4", "--tsfm", "moirai"], monkeypatch, tmp_path)
    grid = record(["grid2", "--tsfm", "moirai", "--out", "results/grid/grid2_moirai.csv"], monkeypatch, tmp_path)
    assert cli.OUT_MSG in capsys.readouterr().out
    assert grid == record(["grid2", "--tsfm", "moirai"], monkeypatch, tmp_path)
