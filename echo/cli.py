"""Command line: python echo_poc.py <subcommand> [options] (see docs/COMMANDS.md, or --help); the old flags still work."""

import argparse
import sys

from .data import proportional_configs
from .paths import RESULT_DIRS, model_files, read_results, res_path, write_results
from .baselines import (batchify, context_parrot, context_parrot_fullP, seasonal_mean,
                        seasonal_median, seasonal_naive)
from .models import BY_NAME, CHRONOS_MODELS, DEFAULT_KEYS, TSFM_MODELS, make_chronos, summary_groups
from .grid import add_exceedance, parrot_agreement, read_grid2, run, seed_runs, seed_spread, summarize
from .persistence import patch_test, persistence_test
from .masking import h3_summary, h3_test, mask_cost_test
from .recurrence import explore_interp_summary, h4_gate, h4_summary, h4_test, h4_verdict
from .plausibility import plausibility_rule, plausibility_summary, plausibility_test, position_r2, upward_rows
from .plots import (explain_forecasts, load_explain, plot_by_length, plot_exceed, plot_explain_echo,
                    plot_explain_gap, plot_h3, plot_one, plot_persistence, plot_plausibility,
                    fig_path, plot_dose_abs, plot_h4, plot_t5_samples, typical_seed, typical_seed_gap)

EXAMPLES = """old form (still works, prints the new form; see python echo_poc.py --help):
  python echo_poc.py                          the baselines (new form: baselines)
  python echo_poc.py --h4 --tsfm small,c2     (new form: h4 --tsfm small,c2)
  python echo_poc.py --plot --chronos small --kind burst --amp 3 --seed 3

If several commands are given, the first one in this order runs: --main2, --exceed,
--parrotcorr, --summaries, --t5-samples, --t5-seeds, --explain, --h4-interp, --h4, --realA, --realB,
--grid2, --persist, --h3, --plaus, --maskcost, --plot."""


RAW_ONLY_MSG = ("raw CSV only (run from .venv-moirai): summaries, gates, verdicts and exploratory tables are "
                "written only from .venv; rebuild them there with: python echo_poc.py summaries")


# Removed / no-op options of step 3b c (one CSV per model): the messages they print
CONCAT_MSG = ("concat-grid2 was removed: the grid2 results are one CSV per model in results/grid/grid2/, "
              "read together by main2 / exceed / parrotcorr; nothing to concatenate")
SUFFIX_MSG = ("--suffix is no longer needed: each model writes its own file (e.g. "
              "results/h4/h4/moirai_2_small.csv); ignored")
OUT_MSG = "--out is no longer needed: grid2 writes one CSV per model to results/grid/grid2/; ignored"


def raw_only():
    """True when run from .venv-moirai: only the raw per-series CSV of the models is written.
    ECHO_RAW_ONLY=1 / 0 forces it (tests)."""
    import os
    env = os.environ.get("ECHO_RAW_ONLY")
    if env is not None:
        return env == "1"
    return os.path.basename(os.path.normpath(sys.prefix)).lower() == ".venv-moirai"


# The steps of rebuild, in order: (label, arguments after the interpreter); stops at the first error
REBUILD_STEPS = (
    ("main2", ["echo_poc.py", "main2"]),
    ("summaries", ["echo_poc.py", "summaries"]),
    ("make_doc", ["scripts/make_doc.py"]),
    ("check_doc_numbers", ["scripts/check_doc_numbers.py"]),
    ("pytest", ["-m", "pytest", "-q", "-rs"]),
)


def rebuild(fast=False, run=None):
    """Rebuild everything without GPU, from the repo root: figures and summaries, the docx, its
    number check, the tests. fast: pytest -m "not slow"; run: the step runner (tests), default
    subprocess.run. Prints a summary (OK / FAILED / not run per step); returns the exit code."""
    import os
    import subprocess
    import time
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    run = run or (lambda cmd: subprocess.run(cmd, cwd=root, env=env).returncode)
    status, code = [], 0
    for label, args in REBUILD_STEPS:
        cmd = [sys.executable, *args] + (["-m", "not slow"] if fast and label == "pytest" else [])
        print(f"\n=== rebuild: {label}: {' '.join(cmd[1:])}", flush=True)
        t0 = time.time()
        code = run(cmd)
        status.append((label, "OK" if code == 0 else f"FAILED (exit {code})", time.time() - t0))
        if code != 0:
            break
    status += [(label, "not run", 0.0) for label, _ in REBUILD_STEPS[len(status):]]
    print("\n=== rebuild summary")
    for label, st, sec in status:
        print(f"  {label:18s} {st:18s} {sec:6.0f} s")
    failed = [label for label, st, _ in status if st.startswith("FAILED")]
    print("rebuild: OK" if code == 0 else f"rebuild: FAILED at {failed[0]}")
    return code


def h4_report():
    """Gate, summary, verdicts and figure from results/h4/h4/ (baselines.csv + one CSV per model; no models run)."""
    import pandas as pd
    files = model_files("h4")
    df = read_results("h4")
    gate = pd.DataFrame(h4_gate(df), columns=["check", "ok", "detail"])
    gate.to_csv(res_path("h4_gate.csv"), index=False)
    print(f"gate ({", ".join(files)}): {int(gate.ok.sum())} of {len(gate)} checks pass")
    for row in gate[~gate.ok].itertuples():
        print("  FAIL", row.check, "|", row.detail)
    summ = h4_summary(df)
    summ.to_csv(res_path("h4_summary.csv"), index=False)
    print(f"saved: {res_path('h4_gate.csv')}, {res_path('h4_summary.csv')},", plot_h4(summ))
    for how in ("nan_mask", "seasonal_med3"):
        print(f"{how}: {h4_verdict(summ, how)[0]}")
    return gate, summ


def real_windows_ctx():
    """The 100 pilot windows (seed 0) and their clean contexts (100, 192), rebuilt from data/real/;
    checked against results/real/real_windows.csv when it exists (the windows of experiment A)."""
    import os
    import pandas as pd
    from .real import REGIONS, RESULTS, candidate_windows, load_region, select_windows, window_arrays
    data = {r: load_region(r) for r in REGIONS}
    win = select_windows(candidate_windows(data), seed=0)
    path = f"{RESULTS}/real_windows.csv"
    if os.path.exists(path):
        saved = pd.read_csv(path)
        assert saved[["region", "origin"]].equals(win[["region", "origin"]].reset_index(drop=True)),             f"the windows differ from {path}"
    return win, window_arrays(win, data)[0]


def real_A_report():
    """Gate, summary (cluster CIs), verdict (+ the same rule on σ = mad, reported only), the figure of
    experiment A and the exploratory threshold table (threshold_sensitivity.csv), from the per-window rows
    results/real/real_A/ (one CSV per model)."""
    import os
    import pandas as pd
    from .plots import plot_real_vs_synth
    from .real import RESULTS, real_A_gate, real_A_summary, real_A_verdict, threshold_sensitivity
    files = model_files("real_A")
    df = read_results("real_A")
    gate = pd.DataFrame(real_A_gate(df), columns=["check", "ok", "detail"])
    gate.to_csv(f"{RESULTS}/real_A_gate.csv", index=False)
    print(f"gate A ({", ".join(files)}): {int(gate.ok.sum())} of {len(gate)} checks pass")
    for row in gate.itertuples():
        print(f"  {'ok  ' if row.ok else 'FAIL'} {row.check} | {row.detail}")
    summ = real_A_summary(df)
    summ.to_csv(f"{RESULTS}/real_A_summary.csv", index=False)
    print(f"saved: {RESULTS}/real_A_gate.csv, {RESULTS}/real_A_summary.csv")
    verdicts, group = {}, []
    for sd, name in (("std", "real_A_verdict"), ("mad", "real_A_verdict_mad")):
        res, text, D = real_A_verdict(df, sd_method=sd)
        if res is not None:
            res.to_csv(f"{RESULTS}/{name}.csv", index=False)
            verdicts[sd] = res
            group.append(D)
            print(res.round(3).to_string(index=False))
        print(text)
    if group:
        pd.DataFrame(group).to_csv(f"{RESULTS}/real_A_group.csv", index=False)
        print(f"saved: {RESULTS}/real_A_verdict.csv, real_A_verdict_mad.csv, real_A_group.csv")
    if verdicts and os.path.exists(res_path("summary2_ci.csv")):
        print("saved:", plot_real_vs_synth(summ, pd.read_csv(res_path("summary2_ci.csv")), verdicts,
                                           pd.DataFrame(group)))
    if os.path.exists(res_path("summary2_ci.csv")):
        # exploratory, not pre-registered: the classes at 0.2 / 0.3 / 0.4 (the verdicts stay at 0.3)
        threshold_sensitivity(df, pd.read_csv(res_path("summary2_ci.csv"))).to_csv(
            f"{RESULTS}/threshold_sensitivity.csv", index=False)
        print(f"saved: {RESULTS}/threshold_sensitivity.csv (exploratory)")
    return gate, summ


def real_B_report():
    """Gate B, nan_mask deviations (reported), summary and verdict of experiment B, from the
    per-window rows results/real/real_B/ (one CSV per model; no models run; the windows are rebuilt
    from data/real/ for the per-window expected values)."""
    import pandas as pd
    from .real import RESULTS, real_B_explore, real_B_gate, real_B_nan_deviation, real_B_summary, real_B_verdict
    files = model_files("real_B")
    df = read_results("real_B")
    win, ctx = real_windows_ctx()
    a_df = read_results("real_A")
    gate = real_B_gate(df, ctx, a_df)
    gate.to_csv(f"{RESULTS}/real_B_gate.csv", index=False)
    print(f"gate B ({', '.join(files)}): {int(gate.ok.sum())} of {len(gate)} checks pass")
    with pd.option_context("display.width", 200, "display.max_colwidth", 60):
        print(gate.drop(columns="detail").to_string(index=False, float_format=lambda v: f"{v:.3g}"))
    dev = real_B_nan_deviation(df)
    dev.to_csv(f"{RESULTS}/real_B_nan_deviation.csv", index=False)
    print("nan_mask rows vs. the synthetic 0 / 1 (reported, not gated):")
    print(dev.round(3).to_string(index=False))
    summ = real_B_summary(df)
    summ.to_csv(f"{RESULTS}/real_B_summary.csv", index=False)
    print(f"saved: {RESULTS}/real_B_gate.csv, real_B_nan_deviation.csv, real_B_summary.csv")
    res, text = real_B_verdict(summ)
    if res is not None:
        import re
        import textwrap
        from .plots import plot_real_B
        res.to_csv(f"{RESULTS}/real_B_verdict.csv", index=False)
        print(res.round(3).to_string(index=False))
        # the verdict without its "(E8 untreated >= 0.5)" part; the old split on "), " also cut at "(ii), "
        caption = re.sub(r" \(E8 [^)]*\)", "", text)
        print("saved:", plot_real_B(summ, textwrap.fill(caption, 46)))
    print(text)
    ex = real_B_explore(df)
    ex.to_csv(f"{RESULTS}/real_B_explore.csv", index=False)
    print("exploratory arm (Amendment 2, not in the verdict):")
    print(ex.round(3).to_string(index=False))
    print(f"saved: {RESULTS}/real_B_explore.csv")
    return gate, summ


def h3_figure():
    """H3 figure from all the models of results/h3/h3/ (not the summaries)."""
    df = read_results("h3")
    if df is not None:
        print("saved:", plot_h3(df))


def h3_summaries():
    """h3_summary{suffix}.csv per group of models (summary_groups: the 5 base models, T5, Moirai)."""
    for sfx, names in summary_groups():
        df = read_results("h3", names)
        if df is not None:
            h3_summary(df).to_csv(res_path(f"h3_summary{sfx}.csv"), index=False)
            print(f"saved: {res_path(f'h3_summary{sfx}.csv')}")


def persist_figures():
    """persist_dh{suffix}.png per group of models (summary_groups), from results/persistence/persist_curves/."""
    for sfx, names in summary_groups():
        pc = read_results("persist_curves", names)
        if pc is not None:
            print("saved:", plot_persistence(pc, out=fig_path("persistence", f"persist_dh{sfx}.png")))


def plaus_outputs(figures=True):
    """Plausibility summary / excluded / position R², the decision rule (plaus_rule.csv, RULE_MODELS) and
    figures, from all the models of results/plausibility/plausibility/ (the rule: docs/PLAUS_design.md)."""
    df = read_results("plausibility")
    if df is None:
        return
    summ, excl = plausibility_summary(df)
    summ.to_csv(res_path("plausibility_summary.csv"), index=False)
    excl.to_csv(res_path("plausibility_excluded.csv"), index=False)
    position_r2(upward_rows(df)).to_csv(res_path("plaus_position_r2.csv"), index=False)
    plausibility_rule(summ).to_csv(res_path("plaus_rule.csv"), index=False)
    print(f"saved: {res_path('plausibility_summary.csv')} / _excluded / plaus_position_r2.csv / plaus_rule.csv")
    if figures:
        print("saved:", plot_dose_abs(df, out=fig_path("plausibility", "plaus_dose_abs.png"))[0])
        print("saved:", *plot_plausibility(df, out_pos=fig_path("plausibility", "plaus_positions.png"),
                                           out_dose=fig_path("plausibility", "plaus_dose.png")))


def old_parser():
    """The parser of the old form (python echo_poc.py --h4 ...): command flags + the options."""
    p = argparse.ArgumentParser(prog="echo_poc.py", allow_abbrev=False,
                                description="The echo of anomalies in TSFMs: experiments and figures.",
                                epilog=EXAMPLES, formatter_class=argparse.RawDescriptionHelpFormatter)
    cmd = p.add_argument_group("commands (from CSVs, no GPU)")
    cmd.add_argument("--main2", action="store_true", help="figures by anomaly length from results/grid/grid2/")
    cmd.add_argument("--exceed", action="store_true", help="interval exceedance from results/grid/grid2/")
    cmd.add_argument("--parrotcorr", action="store_true",
                     help="TSFM echo vs. context parroting echo, series by series (results/grid/grid2/) "
                          f"-> {res_path('parrot_agreement.csv')}")
    cmd.add_argument("--summaries", action="store_true",
                     help="rebuild h3_summary, plausibility_summary / _excluded, plaus_position_r2, plaus_rule, H4 report, "
                          "the real-data pilot A and B reports (results/real/, figures/real/real_vs_synth.png) "
                          "and the persistence / plausibility figures from the per-series CSVs "
                          "(one CSV per model; every group of models at once)")
    run_ = p.add_argument_group("commands (run models)")
    run_.add_argument("--grid2", action="store_true", help="anomalies proportional to P -> results/grid/grid2/")
    run_.add_argument("--persist", action="store_true", help="persistence vs. phase, patch test (TSFMs)")
    run_.add_argument("--h3", action="store_true", help="H3: masking / interpolation / imputation (TSFMs)")
    run_.add_argument("--plaus", action="store_true", help="plausibility: position x range x direction (TSFMs)")
    run_.add_argument("--maskcost", action="store_true", help="cost of a false alarm (TSFMs)")
    run_.add_argument("--h4", action="store_true",
                      help="H4: anomaly repeated in the last m periods x remedy -> results/h4/h4/<model>.csv, "
                           "then gate + summary + figure from all of results/h4/h4/ (no TSFM given = gate on CPU)")
    run_.add_argument("--h4-interp", action="store_true",
                      help="exploratory (not pre-registered): H4 with our linear interpolation, m = 1 and 8 "
                           "-> results/h4/explore_h4_interp/<model>.csv")
    run_.add_argument("--t5-seeds", action="store_true",
                      help="Chronos T5 under several sampling seeds (--seeds), burst P/2 and P, 5 sigma, k = 1 "
                           f"-> {res_path('t5_seed_variability.csv')} + spread of the mean / of a single series")
    run_.add_argument("--t5-samples", action="store_true",
                      help="exploratory: the persistence twins through all 20 T5 sample paths -> "
                           f"{res_path('explore_t5_samples*.csv')} / .npz, figures/persistence/t5_samples.png")
    run_.add_argument("--realA", action="store_true",
                      help="real-data pilot, experiment A (docs/REAL_design.md): windows -> "
                           "results/real/real_windows.csv, echo -> results/real/real_A/<model>.csv, then "
                           "gate + summary + verdict (std; mad reported only) + figures/real/real_vs_synth.png "
                           "from all of results/real/real_A/ (no TSFM given = gate on CPU)")
    run_.add_argument("--realB", action="store_true",
                      help="real-data pilot, experiment B (docs/REAL_design.md, section 8): the same 100 "
                           "windows, burst P/2 5σ on the last m = 1 / 8 days x remedy (untreated, nan_mask, "
                           "interp) on day −1, + the exploratory arm of Amendment 2 (m = 2; seasonal_med3) "
                           "-> results/real/real_B/<model>.csv, then gate B + summary + verdict + "
                           "real_B_explore.csv from all of results/real/real_B/ (no TSFM given = gate on CPU)")
    run_.add_argument("--plot", action="store_true", help="one series per model: forecasts and d(h)")
    run_.add_argument("--explain", action="store_true",
                      help="explanatory figures (figures/explain/): forecasts of the given models are "
                           "saved to results/explain/explain.npz (explain_moirai.npz for Moirai), figures drawn "
                           "from all explain*.npz")
    add_options(p)
    return p


def add_options(p):
    """The options shared by the old form and every subcommand (models, sizes, files)."""
    mod = p.add_argument_group("models")
    mod.add_argument("--chronos", nargs="?", const="", metavar="KEYS",
                     help=f"Chronos models, comma-separated ({','.join(CHRONOS_MODELS)}); alone = all")
    mod.add_argument("--tsfm", nargs="?", const="", metavar="KEYS",
                     help=f"TSFMs, comma-separated ({','.join(TSFM_MODELS)}); alone = the 5 base ones")
    opt = p.add_argument_group("options")
    opt.add_argument("--csv", help="input for --main2 / --exceed / --parrotcorr: a folder of per-model CSVs "
                                   "or one CSV (default results/grid/grid2/)")
    opt.add_argument("--out", help="no longer used (one CSV per model, results/grid/grid2/); ignored")
    opt.add_argument("--n", type=int, default=100, help="series per combination (default 100)")
    opt.add_argument("--seeds", default="0,1,2", help="sampling seeds for --t5-seeds (default 0,1,2; 0 = the grid2 rows)")
    opt.add_argument("--period", type=int, default=24, help="period for --plot and the default run")
    opt.add_argument("--seed", type=int, help="series seed for --plot (default 0) / --explain "
                     "(default: the typical series, echo closest to the Bolt small mean) / demo (default 63)")
    opt.add_argument("--kind", default="spike", help="anomaly kind for --plot (spike / burst / level)")
    opt.add_argument("--amp", type=float, default=5.0, help="anomaly amplitude for --plot, in std devs of the series")
    opt.add_argument("--len", type=float, help="--plot: anomaly length as a fraction of P (e.g. 0.5)")
    opt.add_argument("--only", help="--plot: only these model names, comma-separated")
    opt.add_argument("--suffix", default="",
                     help="no longer used: each model writes its own file "
                          "(e.g. results/h4/h4/moirai_2_small.csv); ignored")


# Subcommands of the new form: name -> the attribute of the old command flag (None: no old flag)
SUBCOMMANDS = {
    "grid2": "grid2", "main2": "main2", "exceed": "exceed",
    "parrotcorr": "parrotcorr", "summaries": "summaries", "persist": "persist", "h3": "h3",
    "maskcost": "maskcost", "plaus": "plaus", "h4": "h4", "h4-interp": "h4_interp",
    "t5-seeds": "t5_seeds", "t5-samples": "t5_samples", "explain": "explain", "real-a": "realA",
    "real-b": "realB", "plot": "plot", "baselines": None, "rebuild": None, "demo": None,
}
# One line of help per subcommand (python echo_poc.py --help)
SUB_HELP = {
    "grid2": "anomalies proportional to P + uncertainty (TSFMs, GPU) -> results/grid/grid2/",
    "main2": "figures by anomaly length + summary2_ci.csv, from results/grid/grid2/ (CPU)",
    "exceed": "plausibility A: interval exceedance, from results/grid/grid2/ (CPU)",
    "parrotcorr": "TSFM echo vs. context parroting echo, series by series (CPU)",
    "summaries": "every summary, gate, verdict and report figure, from the per-series CSVs (CPU)",
    "persist": "persistence vs. phase copying, patch boundaries (TSFMs)",
    "h3": "H3: masking / interpolation / imputation (TSFMs)",
    "maskcost": "cost of a false alarm (TSFMs)",
    "plaus": "plausibility B: position x range x direction (TSFMs)",
    "h4": "H4: anomaly repeated in the last m periods x remedy (no --tsfm: baselines = gate on CPU)",
    "h4-interp": "exploratory: H4 with our linear interpolation, m = 1 and 8 (TSFMs)",
    "t5-seeds": "Chronos T5 under several sampling seeds (GPU)",
    "t5-samples": "exploratory: the persistence twins through all 20 T5 sample paths (GPU)",
    "explain": "explanatory figures (forecasts with --tsfm; figures from the saved npz files)",
    "real-a": "real-data pilot, experiment A (no --tsfm: baselines = gate on CPU)",
    "real-b": "real-data pilot, experiment B (no --tsfm: baselines = gate on CPU)",
    "plot": "one series per model: forecasts, interval, d(h) -> figures/examples/",
    "baselines": "the baselines on the default grid, printed (CPU; = the old run without a command)",
    "rebuild": "main2, summaries, scripts/make_doc.py, scripts/check_doc_numbers.py, pytest; stops at the first error",
    "demo": "for the presentation: one series (H4 settings), 3 steps with a pause (Enter), Bolt small + TimesFM "
            "-> figures/demo/",
}
# The order in which the old form picks a command when several flags are given
PRECEDENCE = ("main2", "exceed", "parrotcorr", "summaries", "t5_samples", "t5_seeds",
              "explain", "h4_interp", "h4", "realA", "realB", "grid2", "persist", "h3", "plaus",
              "maskcost", "plot")
OLD_FLAGS = {attr: "--" + (sub if attr != sub else attr) for sub, attr in SUBCOMMANDS.items() if attr}
OLD_FLAGS.update(realA="--realA", realB="--realB")


def new_parser():
    """The parser of the new form: python echo_poc.py <subcommand> [options]."""
    common = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    add_options(common)
    p = argparse.ArgumentParser(prog="echo_poc.py", allow_abbrev=False,
                                description="The echo of anomalies in TSFMs: experiments and figures. "
                                            "The old flags (--h4, --realB, ...) still work and print the new form.",
                                epilog="docs/COMMANDS.md: every command, its outputs and its old flag.")
    sub = p.add_subparsers(dest="command", metavar="<subcommand>", required=True)
    for name, text in SUB_HELP.items():
        sp = sub.add_parser(name, parents=[common], help=text, description=text, allow_abbrev=False)
        if name == "rebuild":
            sp.add_argument("--fast", action="store_true", help="pytest without the slow tests (-m 'not slow')")
    return p


def to_new_form(argv, a):
    """The new form of an old command line (argv: the old arguments, a: their parsed namespace)."""
    attr = next((x for x in PRECEDENCE if getattr(a, x)), None)
    name = next((s for s, x in SUBCOMMANDS.items() if x == attr), "baselines") if attr else "baselines"
    rest = [t for t in argv if t not in OLD_FLAGS.values()]
    return " ".join([name, *rest])


def parse_args(argv=None):
    """Read the command line (argv=None: sys.argv). New form: <subcommand> [options];
    old form: the command flags (--h4 ...), run the same and print the new form."""
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--concat-grid2" in argv or argv[:1] == ["concat-grid2"]:
        print(CONCAT_MSG)
        sys.exit(1)
    if argv and (argv[0] in SUBCOMMANDS or argv[0] in ("-h", "--help")):
        n = new_parser().parse_args(argv)
        a = old_parser().parse_args([])                  # every old command flag False, default options
        for k, v in vars(n).items():
            setattr(a, k, v)
        if SUBCOMMANDS[n.command]:
            setattr(a, SUBCOMMANDS[n.command], True)
        return a
    a = old_parser().parse_args(argv)
    a.command, a.fast = None, False
    print(f"(old form) new form: python echo_poc.py {to_new_form(argv, a)}")
    return a


def main(argv=None):
    a = parse_args(argv)
    if raw_only():
        print(RAW_ONLY_MSG)
        if a.main2 or a.exceed or a.parrotcorr or a.summaries or a.command == "rebuild":
            sys.exit(1)        # these commands only write summaries / tables: nothing to do here

    if a.command == "rebuild":
        sys.exit(rebuild(fast=a.fast))
    if a.command == "demo":
        # the demo for the presentation (echo/demo.py): loads its own 2 models, --seed = another series
        from .demo import main_demo
        sys.exit(main_demo(seed=a.seed))
    if a.suffix:
        print(SUFFIX_MSG)
    if a.out:
        print(OUT_MSG)

    if a.main2:
        # figures for the proportional grid (results/grid/grid2/), no GPU
        import os
        import pandas as pd
        csv = a.csv
        tabs = []
        for metric in ("echo", "echo_q90", "width_in", "width_abs_in"):
            for k in (1, 2):
                path, tab = plot_by_length(csv, k=k, metric=metric)
                tabs.append(tab)
                print(f"saved: {path}")
        os.makedirs(RESULT_DIRS["grid"], exist_ok=True)
        pd.concat(tabs).to_csv(res_path("summary2_ci.csv"), index=False)
        print(f"table with means and CIs: {res_path('summary2_ci.csv')}")
        sys.exit(0)

    if a.exceed:
        # Plausibility step A: interval exceedance, no model runs
        import pandas as pd
        df = add_exceedance(read_grid2(a.csv))
        df.to_csv(res_path("grid2_exceed.csv"), index=False)
        print(f"saved: {res_path('grid2_exceed.csv')}")
        print("saved:", plot_exceed(df))
        sys.exit(0)

    if a.parrotcorr:
        tab = parrot_agreement(read_grid2(a.csv))
        tab.to_csv(res_path("parrot_agreement.csv"), index=False)
        print(f"saved: {res_path('parrot_agreement.csv')}")
        print(tab.round(3).to_string(index=False))
        sys.exit(0)

    if a.summaries:
        # the bootstrap summaries and report figures, rebuilt from the per-series CSVs (no models);
        # every group of models at once (summary_groups: the 5 base models, T5, Moirai)
        import os
        h3_summaries()
        plaus_outputs()
        persist_figures()
        h3_figure()
        if os.path.exists(res_path("explore_t5_samples.npz")):
            from .explore_t5 import load_show
            print("saved:", plot_t5_samples(load_show(res_path("explore_t5_samples.npz"))))
        if model_files("h4"):
            h4_report()
        if model_files("real_A"):
            real_A_report()
        if model_files("real_B"):
            if os.path.exists("data/real/smard_410_DE.csv"):       # gate B needs the windows' data
                real_B_report()
            else:
                print("real_B report skipped: data/real/ is missing (python scripts/fetch_smard.py)")
        sys.exit(0)

    if a.t5_samples:
        # EXPLORATORY (not pre-registered): why does the T5 echo grow with the gap at P = 24?
        import os
        import pandas as pd
        from .explore_t5 import load_show, save_show, t5_samples_summary, t5_samples_test
        name, loader = TSFM_MODELS["t5"]
        rows, show = t5_samples_test(loader().samples, n_series=a.n)
        df = pd.DataFrame(rows)
        os.makedirs(RESULT_DIRS["persistence"], exist_ok=True)
        df.to_csv(res_path("explore_t5_samples.csv"), index=False)
        if raw_only():
            save_show(show, res_path("explore_t5_samples.npz"))
            print(f"saved: {res_path('explore_t5_samples.csv')}, .npz")
            sys.exit(0)
        summ = t5_samples_summary(df)
        summ.to_csv(res_path("explore_t5_samples_summary.csv"), index=False)
        save_show(show, res_path("explore_t5_samples.npz"))
        print(f"saved: {res_path('explore_t5_samples.csv')}, _summary.csv, .npz")
        print(summ.round(3).to_string(index=False))
        print("saved:", plot_t5_samples(load_show(res_path("explore_t5_samples.npz"))))
        sys.exit(0)

    if a.t5_seeds:
        # sampling noise of T5: same series and anomalies, only the sampling seed changes
        import os
        import pandas as pd
        name, loader = TSFM_MODELS["t5"]
        df = pd.DataFrame(seed_runs(loader(), name, seeds=[int(s) for s in a.seeds.split(",")], n_series=a.n))
        os.makedirs(RESULT_DIRS["grid"], exist_ok=True)
        df.to_csv(res_path("t5_seed_variability.csv"), index=False)
        spread, tab = seed_spread(df)
        print(f"saved: {res_path('t5_seed_variability.csv')} ({len(df)} rows)")
        print(tab.round(4).to_string(index=False))
        print(f"mean echo: ±{spread['mean_halfrange']:.4f} (largest half-range across seeds); "
              f"single series: SD across seeds {spread['series_sd']:.4f} (mean)")
        sys.exit(0)

    def baselines(P):
        """The baselines depend on the period, so we rebuild them for every P."""
        return {
            "seasonal_naive": batchify(seasonal_naive, P),
            "seasonal_mean": batchify(seasonal_mean, P),
            "seasonal_median": batchify(seasonal_median, P),
            "context_parrot": batchify(context_parrot),             # Zhang & Gilpin, as published
            "parrot_fullP": batchify(context_parrot_fullP, P),      # variant: copies a full period
        }

    # The Chronos models do not depend on the period: we load them only once
    tsfm = {}
    if a.chronos is not None:
        keys = a.chronos.split(",") if a.chronos else list(CHRONOS_MODELS)
        for key in keys:
            name, model_id = CHRONOS_MODELS[key]
            tsfm[name] = make_chronos(model_id)
    # --tsfm = the 5 base models; --tsfm t5 or --tsfm moirai = only the chosen ones
    # (moirai only with the interpreter from .venv-moirai)
    if a.tsfm is not None:
        for key in (a.tsfm.split(",") if a.tsfm else DEFAULT_KEYS):
            name, loader = TSFM_MODELS[key]
            if name not in tsfm:
                tsfm[name] = loader()

    if a.explain:
        # Moirai runs only in .venv-moirai: there, only its forecasts are saved;
        # the figures are drawn from .venv once all models' npz files exist
        import glob
        # two typical series, each chosen by a fixed rule: echo figure (results/grid/grid2/, Bolt small)
        # and gap figure (persist_series*.csv, Bolt small + Moirai); --seed overrides both
        P = a.period
        seed_echo = typical_seed(period=P) if a.seed is None else a.seed
        seed_gap = typical_seed_gap(period=P) if a.seed is None else a.seed
        if tsfm:
            # one npz per environment: explain_moirai.npz from .venv-moirai, explain.npz from .venv
            moirai_env = all(n in BY_NAME and BY_NAME[n].venv == ".venv-moirai" for n in tsfm)
            out = res_path("explain_moirai.npz" if moirai_env else "explain.npz")
            explain_forecasts(tsfm, sorted({seed_echo, seed_gap}), period=P, out=out)
            print(f"seeds {seed_echo} (echo), {seed_gap} (gap): forecasts saved to {out}")
        data = load_explain(sorted(glob.glob(res_path("explain*.npz"))))
        for plot, seed, models in (
                (plot_explain_echo, seed_echo, ("chronos_bolt_small", "moirai_2_small", "tirex")),
                (plot_explain_gap, seed_gap, ("chronos_bolt_small", "moirai_2_small"))):
            missing = [m for m in models if f"s{seed}__{m}__clean" not in data]
            if missing:
                print(f"{plot.__name__}: not drawn, no forecasts for seed {seed} yet: {missing}")
            else:
                print("saved:", plot(data, seed, models))
        sys.exit(0)

    if a.h4_interp:
        # exploratory, added after the H4 results: is the nan_mask loss of TimesFM / Moirai
        # due to the filling (straight line / mean) or to the model? Same filling, native-NaN models
        import os
        import pandas as pd
        df = pd.DataFrame(h4_test(tsfm, ms=(1, 8), remedies=("untreated", "interp"), n_series=a.n,
                                  baselines=False))
        print("saved:", *write_results(df, "explore_h4_interp"))
        if raw_only():
            sys.exit(0)
        summ = explore_interp_summary(read_results("explore_h4_interp"))
        summ.to_csv(res_path("explore_h4_interp_summary.csv"), index=False)
        print(f"saved: {res_path('explore_h4_interp_summary.csv')}")
        print(summ[["model", "period", "E1", "E1_lo", "E1_hi", "E8", "ratio8", "ratio8_lo", "ratio8_hi"]]
              .round(3).to_string(index=False))
        sys.exit(0)

    if a.h4:
        # H4 (docs/H4_design.md); from .venv-moirai: Moirai only (no baselines)
        import pandas as pd
        df = pd.DataFrame(h4_test(tsfm, n_series=a.n, baselines=not raw_only()))
        print("saved:", *write_results(df, "h4", baselines=not raw_only()), f"({len(df)} rows)")
        if raw_only():
            sys.exit(0)
        h4_report()
        sys.exit(0)

    if a.realA:
        # real-data pilot, experiment A (docs/REAL_design.md); from .venv-moirai: Moirai only (no baselines)
        import os
        import pandas as pd
        from .real import (REGIONS, RESULTS, candidate_windows, load_region, real_A_rows, select_windows,
                           window_arrays)
        data = {r: load_region(r) for r in REGIONS}
        cand = candidate_windows(data)
        win = select_windows(cand, seed=0)
        os.makedirs(RESULTS, exist_ok=True)
        win.drop(columns="i0").to_csv(f"{RESULTS}/real_windows.csv", index=False)
        print(f"candidates {len(cand)}; excluded: " + ", ".join(
            f"{k} {int(cand.reasons.str.contains(k).sum())}" for k in ("holiday", "dst", "missing", "extreme"))
              + f"; eligible {int((cand.reasons == '').sum())}")
        print(f"saved: {RESULTS}/real_windows.csv ({len(win)} windows, {win.week.nunique()} clusters = ISO weeks)")
        print(win.pivot_table(index="region", columns="month", values="origin", aggfunc="count", fill_value=0)
              .reindex(list(REGIONS)).to_string())
        ctx, truth = window_arrays(win, data)
        models = {**(baselines(24) if not raw_only() else {}), **tsfm}
        df = pd.DataFrame(real_A_rows(models, win, ctx, truth))
        print("saved:", *write_results(df, "real_A", baselines=not raw_only()),
              f"({len(df)} rows, models: {', '.join(models)})")
        if raw_only():
            sys.exit(0)
        real_A_report()
        sys.exit(0)

    if a.realB:
        # real-data pilot, experiment B (docs/REAL_design.md); from .venv-moirai: Moirai only (no baselines)
        import pandas as pd
        from .real import real_B_rows
        from .recurrence import h4_baselines
        win, ctx = real_windows_ctx()
        models = {**(h4_baselines(24) if not raw_only() else {}), **tsfm}
        df = pd.DataFrame(real_B_rows(models, win, ctx))
        print("saved:", *write_results(df, "real_B", baselines=not raw_only()),
              f"({len(df)} rows, models: {', '.join(models)})")
        if raw_only():
            sys.exit(0)
        real_B_report()
        sys.exit(0)

    if a.grid2:
        # Anomalies proportional to the period: bursts of P/4, P/2, P and a level of P.
        # Also saves the echo on q0.9 + the interval width (TSFMs only).
        import os
        import pandas as pd
        kinds_fracs = [("burst", 0.25), ("burst", 0.5), ("burst", 1.0), ("level", 1.0)]
        rows = []
        for P in (24, 48):
            cfg = proportional_configs(P, kinds_fracs)
            print(f"P={P}: {cfg}")
            rows += run({**baselines(P), **tsfm}, period=P, configs=cfg, n_series=a.n)
        print("saved:", *write_results(pd.DataFrame(rows), "grid2", baselines=not raw_only()),
              f"({len(rows)} rows)\n")
        print(summarize(rows).to_string())
        sys.exit(0)

    if a.persist:
        # the control tests (persistence, patch boundaries), TSFMs only
        import os
        import pandas as pd
        s_rows, curves = persistence_test(tsfm, n_series=a.n)
        s_rows += patch_test(tsfm, n_series=a.n)
        print("saved:", *write_results(pd.DataFrame(s_rows), "persist_series"),
              *write_results(pd.DataFrame(curves), "persist_curves"))
        if not raw_only():
            persist_figures()
        sys.exit(0)

    if a.h3:
        # H3: masking / interpolation / seasonal imputation of the anomaly (TSFMs only)
        import os
        import pandas as pd
        df = pd.DataFrame(h3_test(tsfm, n_series=a.n))
        print("saved:", *write_results(df, "h3"))
        if raw_only():
            sys.exit(0)
        h3_summaries()
        h3_figure()
        sys.exit(0)

    if a.plaus:
        # Plausibility step B: position in the cycle × within/beyond range × direction
        import os
        import pandas as pd
        df = pd.DataFrame(plausibility_test(tsfm, n_series=a.n))
        print("saved:", *write_results(df, "plausibility"))
        if raw_only():
            sys.exit(0)
        plaus_outputs()
        sys.exit(0)

    if a.maskcost:
        # cost of a false alarm: NaN mask on a normal segment
        import os
        import pandas as pd
        df = pd.DataFrame(mask_cost_test(tsfm, n_series=a.n))
        print("saved:", *write_results(df, "mask_cost"))
        sys.exit(0)

    P = a.period
    forecasters = {**baselines(P), **tsfm}
    if a.plot:
        # one figure per model, at k=1 and k=2, then stop
        amp = int(a.amp) if a.amp.is_integer() else a.amp   # "amp3" in the file name, not "amp3.0"
        # --len 0.5 = anomaly of P/2, with a proportional offset as in --grid2;
        # without --len, the old fixed values remain (6 steps, offset 5)
        L, off = 6, 5
        if a.len is not None:
            cfg = proportional_configs(P, [(a.kind, a.len)])[0]
            L, off = cfg.L, cfg.offset
        for name, f in forecasters.items():
            if a.only and name not in a.only.split(","):   # e.g. --only chronos_2
                continue
            for k in (1, 2):
                path, r_in, r_abs, r_out = plot_one(f, name, period=P, kind=a.kind,
                                                    amp=amp, k=k, seed=a.seed or 0,
                                                    burst_len=L, offset=off)
                print(f"{path}: echo={r_in:.3f}, echo_abs={r_abs:.3f}, control={r_out:.3f}")
        sys.exit(0)
    rows = run(forecasters, period=P)
    print(summarize(rows).to_string())
