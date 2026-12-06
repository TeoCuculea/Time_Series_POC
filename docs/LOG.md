# Log

The step-by-step log of the project (question → what was run → what came out), oldest first.
Until 6 Dec 2026 (reorganization, step 3) the first two parts were in README.md; moved here unchanged.
Their commands are in the old form, which still works (`docs/COMMANDS.md`).

## Log — 22 November 2026

Each step: the question → what was run → what came out. The full numbers are in
the CSVs in `results/`; the tags mark the code version that produced them.

1. **Environment + baselines** (`d9b458d`). Seasonal naive gives 1, the
   per-phase mean 0.125, the median ≈ 0: the metric works.
2. **Chronos-Bolt small, base, Chronos-2** (`f6cb9de`, `6487bdf`). 6-step
   burst: echo ~0.1 or lower; for spikes (1 point) and at k=2 ≈ 0.
3. **Initial grid + figure with CIs** (`1dcfe7f`, `3229f8c`). No model reaches
   0.3. Design problem: the 6-step burst is P/4 at P=24 but P/8 at P=48.
4. **Anomalies proportional to the period** (`6206acb`, tag `grid2-2026-11-22`).
   **Duration matters more than amplitude:** from P/2 upwards, Bolt has an
   echo of 0.3–0.6; short anomalies are filtered out. The q0.1–q0.9 interval
   widens a lot after the anomaly.
5. **TimesFM 2.5 + TiRex, control tests** (`77f455d`, tag
   `grid2-5models-2026-11-22`).
   - Persistence: the effect appears in the phase window, not at the start of
     the horizon → **phase copying**, with more weight on recent anomalies
     (Bolt small: 1.00 → 0.92 → 0.59 → 0.31 with distance).
   - One-period level: all models follow the level (echo ≈ 1) — not phase memory.
   - The newer models (Chronos-2 at P=48, TimesFM, TiRex) have a small echo.
   - Patch boundaries do not explain Chronos-2's bimodality.
6. **H3 — masking the anomaly** (`63c65e5`). For the models with an echo (Bolt,
   Chronos-2 at P=24), the NaN mask reduces the echo by 97–99%, and a partial
   mask (central 50%) still by 63–88%. NaN is better than linear interpolation.
7. **Plausibility** (`8d7e9fe`, `0d2bbcc`, tag `plausibility-2026-11-22`).
   Hypothesis: models copy anomalies that stay within the series' normal
   range. The decision rule is met only for TiRex, P=48, on the slope.
8. **Dose–response on absolute amplitude + cost of the gap** (`e50b7a8`).
   - The position curves overlap (position ΔR² 0.004–0.07): **the echo depends
     on the anomaly's size, not on whether it leaves the range.**
   - False alarm (mask on a normal segment, k=1): Chronos and TiRex lose little
     (+1–11% MAE); TimesFM +127–131%, because it fills the gap with a straight
     line. Our own linear interpolation (`interp`) is costly for **all** models
     (+65–270%). Filled with y[t−P], the cost drops to +0.4–2.2%.
9. **Chronos T5 + Moirai 2.0 — in progress** (`791f373`). Wrappers written, not
   yet run on the grid. Moirai runs from `.venv-moirai` (see `NOTES.md`).
   Chronos T5 with 20 samples: mean echo stable across seeds
   (0.242–0.244 at P=24, P/2, 5σ); the 100-sample test did not finish.
10. **Refactoring** — `echo_poc.py` (1,500 lines) split into the `echo/`
    package. Verified: grid, main, main2, exceed, H3, plausibility,
    persistence and `plot_one` give exactly the same numbers as before.
11. **Translation to English** — comments, docstrings, messages, figure labels,
    README and NOTES. Verified: the code (AST without strings) is unchanged and
    the CSVs regenerated without GPU are identical.

## Log — 1 December 2026 (branch `refactor`)

12. **Refactoring + fixes.** Each step: tests pass, and the experiments
    rerun without GPU (baselines + a fake quantile model) and with Chronos-Bolt
    small give identical CSVs.
    - Sanity tests (`tests/`): seasonal naive 1 / 0, seasonal mean 1/8,
      median ≈ 0, `layout`, `make_twins`, CLI options.
    - **Fix, context parroting:** the old code allowed matches ending up to
      L − 1 (overlapping the query). `context_parrot` is now exactly the
      published algorithm (matches end at L − D at the latest); the fullP
      variant is kept separately (see "Two parroting baselines"). Baseline rows
      of `grid2.csv` / `grid.csv` rerun, `parrot_fullP` rows added; seasonal
      and TSFM rows unchanged. `context_parrot` changed in 26% of the grid2
      rows (all at k=1): burst P/2 at 5σ 0.20 / 0.17 (same means), burst P
      0.12–0.27 instead of −0.13–0.25, level P 0.70–1.0 instead of 0.91–0.98.
      In `grid.csv` no row changed.
    - **Fix, `h3_summary`:** reduction = NaN when the untreated echo is < 0.2
      (column `valid`); 215 of 300 groups.
    - Speed: the clean twins are forecast once per model and P in `run()`.
    - For real data: `make_twins(clean, ...)`, `n_periods_ctx` everywhere,
      `inject(sd_method="mad")`, `repair("seasonal_med3")`, context-length checks.
    - `AnomalyConfig`, `Forecaster` Protocol, `argparse` (with `--help`).

13. **Moirai 2.0 small + Chronos T5 small on the proportional grid** (n = 100,
    separate files `results/grid/grid2_moirai.csv`, `results/grid/grid2_t5.csv`; their
    baseline rows equal those of `grid2.csv`). Moirai passed the pre-grid checks
    (see `docs/MODELS.md`). Burst P/2, 5σ, k = 1 (P = 24 / 48): Moirai 0.44 / 0.26,
    T5 0.24 / 0.05; burst P: Moirai 0.57 / 0.05, T5 0.34 / 0.02. Moirai has an
    echo ≥ 0.2, so `--persist` and `--h3` were run too (`*_moirai.csv`): the
    effect follows the phase window and does not fade with distance
    (0.41–0.46 at P = 24), but at k = 2 it is 0.00 at P = 24 (0.08–0.10 at
    P = 48): Moirai copies only the last period. The NaN mask removes the echo
    and overshoots (−0.03 / −0.10): the cost of the gap, as in the false-alarm
    test (`results/h3/mask_cost_moirai.csv`, run on CPU: +59% / +176% MAE at k = 1,
    like TimesFM). The T5 and Moirai rows were then added to `grid2.csv`
    (summaries and figures now show 7 models); this step is
    `--concat-grid2`: it keeps the .venv models of `grid2.csv`, drops any
    `chronos_t5_small` / `moirai_2_small` rows and adds those of the two
    files (rows ordered by configuration, then .venv models, T5, Moirai).
    Rebuilt this way, `grid2.csv` is byte-identical to the committed one. T5: the chunk of series ×
    samples was lowered to 600 (1500 overflowed the 16 GB GPU on 100-series
    batches). New option `--suffix` keeps earlier results when re-running
    `--persist` / `--h3` / `--plaus` / `--maskcost` for one model.

14. **English names, bootstrap seed per group** (2 Dec 2026). The CSV labels and
    columns were renamed to English (`scripts/migrate_names_en.py`, numbers
    unchanged). The bootstrap summaries now use one seed per group, derived
    from the group key, instead of one random stream shared in visiting order:
    all means are unchanged, the CI bounds moved by at most 0.01–0.03 on the
    echo scale (sampling noise of the bootstrap). `position_r2` now drops the 25
    rows (of 69,070) beyond the last amplitude bin, which made R² depend on the
    label names; ΔR² stays 0.004–0.07.

15. **H4, Chronos T5 everywhere, parroting check** (2 Dec 2026). H4 pre-registered in
    `docs/H4_design.md` (one amendment before any TSFM run). Gate 41 of 41. Without a remedy
    every model follows the recurrent pattern (E8 ≈ 1); nan_mask keeps it (K fails in 4 of 14
    cells, all at TimesFM / Moirai, which fill the gap themselves); exploratory: our straight
    line removes the pattern for native-NaN models too (ratio 0.05–0.85). T5 on H3 / false-alarm
    cost / persistence (`*_t5.csv`) behaves like Bolt with NaN. Parroting: no series-level
    agreement with any TSFM.
16. **Document checks, T5 sampling** (4 Dec 2026). `scripts/check_doc_numbers.py` checks every
    result-like number of the docx (4 corrected). `--t5-seeds`: 3 sampling seeds; the mean
    echo moves by ≤ ±0.01 (P = 24), a single series by ~0.03. `--t5-samples` (exploratory):
    the T5 echo at P = 24 grows with the gap (0.15 → 0.23 from gap 0 to P/2); the same on the
    sample means (0.18 → 0.25), and the spread of the 20 paths in the window does not grow
    late in the horizon, so the median does not explain it: more series copy at all
    (7% → 19% with echo > 0.5).
17. **Real-data pilot, steps 1–3** (4 Dec 2026). SMARD series 410 (5 German regions, 8,088 h
    each, no gap) via `scripts/fetch_smard.py`; design pre-registered in `docs/REAL_design.md`
    before any run. `--realA` without a TSFM: 465 candidate windows, 296 eligible, sample of 100
    (35 ISO-week clusters); gate A on the baselines passes 32 of 32 (deviations ~1e-16).
    Experiment A (7 TSFMs, `--realA`): **replicates** by the pre-registered rule (6 of 6, none
    contradicts; high − low group D = 0.29 [0.26; 0.32], 35 clusters). With σ = mad (robustness,
    not in the verdict; σ_mad ≈ 0.5 σ_std) Bolt base and TimesFM cross 0.3 and the same rule
    would give 4 of 6, 2 contradicting.
18. **Pilot outputs in their own folder; pilot figure and docx section** (6 Dec 2026). All
    pilot outputs moved (`git mv`) to `results/real/` (later also `real_B*`), figures to
    `figures/real/`. `figures/real/real_vs_synth.png`: per model, the synthetic echo (P = 24)
    next to the real one at the verdict cell, with CIs, the 0.3 line, σ = std and σ = mad side
    by side; drawn from the CSVs by `--realA` and `--summaries`. The same rule on σ = mad is
    now saved too (`real_A_verdict_mad.csv`, D per σ in `real_A_group.csv`). New docx section
    5.8, generated from these CSVs and checked by `scripts/check_doc_numbers.py`. The docx no
    longer contradicts it: pilot row in 6, the real-data limitation in 7 (one set, one
    configuration, the class depends on σ), the facts of "Date reale" in 8; the subtitle date is
    generated (`--date`). Dated note in `docs/REAL_design.md` (paths, robustness files).
19. **Experiment B, step 1: code + gate B on CPU** (6 Dec 2026). `--realB` without a TSFM: gate B
    passes 13 of 13 (untreated exact; nan_mask equal to the per-window values; m = 1 untreated ==
    experiment A window by window, |diff| 0). On real load the nan_mask baselines deviate a little
    from 0 / 1 (naive −0.01, mean −0.02 on average), and interp also cuts the normal daytime hump
    (naive with interp: −0.29 at m = 1 and 8). No TSFM run yet.
    Amendment 2 (written after this gate, before any TSFM run for B): exploratory arm
    (untreated and nan_mask at m = 2, seasonal_med3 at m = 1 and 2), predictions, how (ii) is
    read, extended gate. Extended gate on the baselines: 21 of 21. With seasonal_med3 at m = 1,
    naive gives −0.08 for Thursday origins (a Sunday among days −2..−4) and 0.00 for Friday ones.
20. **Experiment B, TSFM run** (6 Dec 2026). `--realB --tsfm small,base,c2,timesfm,tirex,t5`
    (.venv, ~1.5 min) and `--realB --tsfm moirai --suffix _moirai` (.venv-moirai, ~0.5 min).
    Gate B 28 of 28 (m = 1 untreated == A for every model, |diff| 0). Pre-registered verdict:
    **B replicates** (5 of 5 native-NaN models applicable, 5 pass (i) and (ii)). Exploratory
    arm in `real_B_explore.csv`. Not interpreted yet.
21. **Experiment B in the docx** (6 Dec 2026). Section 5.9 of the POC docx, generated from
    `results/real/real_B_*.csv`: design and rule, main table (E8 untreated, E1 nan_mask, K
    with nan_mask and interp, (ii), passes), verdict, Moirai and TimesFM as reported models
    (uni2ts fills NaN with the causal mean and gives Moirai the observed mask; TimesFM
    interpolates NaN itself, so nan_mask = interp), and the exploratory arm marked as outside
    the verdict. Figure `figures/real/real_B.png` (K per model, nan_mask next to interp, line
    0.8), drawn by `--realB` and `--summaries`. Pilot row in 6 and section 8 updated;
    `check_doc_numbers.py`: 747 checks, 0 differences, 0 numbers not covered.
22. **Two sentences added to the docx** (6 Dec 2026). Section 3: the 0.3 threshold of H1 is a
    convention fixed before the first run, not derived from theory. Section 5.7, from
    `results/h4/h4_summary.csv`: without a remedy most models already treat m = 2 as a pattern (E2
    range, cells with E2 ≥ 0.5), and with seasonal_med3 E2 stays at most its maximum.
    `check_doc_numbers.py`: 753 checks, 0 differences, 0 numbers not covered (the new reference).

## 6 Dec 2026 — reorganization, step 2: cleanup

- Tag `pre-cleanup` (commit a0f5a4b, pushed) before any deletion. **Grid v1 is at that tag:**
  `results/legacy/grid.csv` (the first grid: 6-step burst, P = 24 / 48, 30 series; before
  step 1 at `results/grid.csv`), `results/legacy/summary_ci.csv`, the commands `--grid`
  and `--main` and `plot_main` in `echo/plots.py`. To look at it:
  `git checkout pre-cleanup -- results/legacy/grid.csv` (or `git show pre-cleanup:results/legacy/grid.csv`).
  The docx never used them.
- Removed: grid v1 (above), the figures `figures/grid/main_echo_k1.png` / `_k2.png` (not
  versioned), `scripts/migrate_names_en.py` (one-off renaming of 2 Dec 2026) with its test,
  the `__pycache__/` folders and `.pytest_cache/`.
- Tests: 110 → 106, exactly the 4 tests of what was removed (the migration test, the `grid` and
  `main` entries of `tests/data/cli_calls.json`, the `--main` case of the raw-only test). 106
  is the new reference.
- Moved: `docs/make_doc.py` → `scripts/make_doc.py` (the docx stays in `docs/`), `NOTES.md` →
  `docs/MODELS.md`; new `requirements-lock-moirai.txt` (`pip freeze` of `.venv-moirai`, how to
  install it in `docs/MODELS.md`). README: the hypotheses without numbers, one sentence each
  and a pointer to the docx. `tests/test_sanity.py` split into `test_metrics.py`,
  `test_baselines.py`, `test_h3_h4.py`, `test_real.py`, `test_cli.py` (the same 53 tests, code
  moved verbatim), the shared fixture `fake_real` in `tests/conftest.py`.
- Figures: `save_fig` (`echo/plots.py`) writes every PNG with fixed metadata (no matplotlib
  version; pixels unchanged, 19 of 19 checked). Versioned: the 7 figures the docx embeds (6) or
  cites by path (`t5_samples.png`) and the 12 GPU-only examples `figures/examples/one_*.png`
  (exceptions in `.gitignore`). Tests: 106 → 108 (the `.gitignore` list = make_doc.py + the
  examples; the 7 docx figures redrawn on CPU equal git byte for byte). Reference: 108 tests,
  753 checks.

## 6 Dec 2026 — reorganization, step 3: subcommands (branch `cli-subcommands`)

- New form `python echo_poc.py <subcommand> [options]`, 20 subcommands (`docs/COMMANDS.md`). The old
  flags are aliases: they run the same and print the new form; `tests/test_cli_equivalence.py` checks that
  the new form of each of the 30 recorded commands gives the same calls as the old one
  (`tests/data/cli_calls.json` unchanged).
- `rebuild`: `main2`, `summaries`, `scripts/make_doc.py`, `scripts/check_doc_numbers.py`, `pytest`, in this
  order; stops at the first error and prints which step failed. From `.venv-moirai` it stops (raw-only rule).
- `--chronos` stays as a deprecated alias (same models as `--tsfm small,base,c2`, same loader), so old
  command lines and the recorded calls do not change. The run without a command = the `baselines`
  subcommand. `echo_poc.py` no longer does `from echo import *` (nothing imported from `echo_poc`;
  import from `echo.*`).
- README shortened (three recipes, folder structure, tests, links); the command table and the output
  conventions moved to `docs/COMMANDS.md`, the README logs to this file (unchanged). The docx section
  "Reproducere" points to `docs/COMMANDS.md` and `docs/LOG.md` and names `rebuild` (text only, no number).

## 6 Dec 2026 — reorganization, step 3b (a): the model registry (branch `refactor-models`)

- `MODELS` in `echo/models.py`: one `ModelSpec` per TSFM (CLI key, CSV name, display name, short name in
  the docx text, NaN handling, environment, in the H4 / B rule, colour, marker, Chronos ID, loader). The
  NaN handling moved there from `echo/recurrence.py` (with the baselines', `BASELINE_NAN`).
- Read from it: the CLI (`CHRONOS_MODELS`, `TSFM_MODELS`, `DEFAULT_KEYS`), the figures (`TSFM_STYLE`,
  `REAL_B_ORDER`), H4 (`NAN_HANDLING`), the pilot (`B_NATIVE = NAN_RULE`), `scripts/make_doc.py` and
  `scripts/check_doc_numbers.py` (names, labels, short names, the native-NaN models). Orders fixed by a
  design or by a sentence of the docx (e.g. the verdict-A order) stay where they are.
- `tests/test_models_registry.py`: the registry reproduces exactly the old dicts (copied verbatim from
  commit 038e642) and each loader calls the same wrapper with the same arguments.

## 6 Dec 2026 — deterministic docx (branch `refactor-models`)

- `scripts/make_doc.py` (`save_fixed`): created / modified in `docProps/core.xml` and the time stamps of the
  zip entries = the status date (`--date`, 00:00 UTC); before, the zip stamps were the time of the run and
  core.xml kept the python-docx template dates (23 Dec 2013). The same content and the same `--date` give
  the same bytes (`tests/test_docs.py`), so `rebuild` on the same day leaves the docx unchanged in git.

## 6 Dec 2026 — reorganization, step 3b (b): echo/plots/ by experiment (branch `refactor-models`)

- `echo/plots.py` (1109 lines) → the package `echo/plots/`: `common.py` (save_fig, colours, model styles,
  `H1_THRESHOLD`, two small helpers), `examples.py`, `grid.py`, `persistence.py`, `plausibility.py`, `h3.py`,
  `h4.py`, `explain.py`, `real.py`. Pure code move: the 33 top-level statements have the same AST as before
  (the relative imports gain one dot); the two section-header comments became module docstrings.
- `echo/plots/__init__.py` re-exports the 49 public names of the old module (`__all__`), so
  `from echo.plots import ...` and `from echo import *` give the same names; without `__all__`,
  `from echo import *` would have replaced `echo.grid`, `echo.real`, ... by the figure submodules.
- Figures: the 22 drawn on CPU (`main2`, `exceed`, `summaries`, `explain`) and 3 `plot_one` with baselines
  are identical byte for byte to those drawn before the split (SHA-256); `tests/test_plots_package.py`
  (the names, the module of each figure, the experiment modules not hidden).

## 6 Dec 2026 — reorganization, step 3b (c): one CSV per model (branch `refactor-models`)

- The 23 per-series CSVs of 10 experiments (e.g. `results/h4/h4.csv` + `h4_moirai.csv`) → 70 files in one
  folder per experiment, `baselines.csv` + `<model>.csv` (`MODEL_DIRS` in `echo/paths.py`; table in
  `docs/COMMANDS.md`, "Results: one CSV per model"). One-off script `scripts/migrate_one_csv_per_model.py`:
  text level (rows copied as they were), checks that every model is in the registry and that the new files
  hold exactly the old rows; the T5 / Moirai rows that `grid2.csv` held twice (concat-grid2) were checked to
  be the same text and kept once. The old files are in git history up to commit `eab7fe3`.
- Reading: `read_results` (fixed order: `baselines.csv`, then the registry order); a file that is neither
  `baselines.csv` nor a registered model stops the run with its name (`UnknownResultFile`). `read_grid2`
  gives the grid2 rows in the order of the old `grid2.csv` (the only order an output depended on:
  `grid2_exceed.csv`). Writing: `write_results`, one file per model; `baselines.csv` written once, a later
  run with different baseline rows stops (replaces the check of `concat-grid2`).
- CLI: `concat-grid2` / `--concat-grid2` removed (exit 1 with a message); `--suffix` and `--out` ignored with a
  message; `summaries` does all models in one call (the `_t5` / `_moirai` summaries and figures by
  `summary_groups()` in `echo/models.py`); `persist`, `h3`, `plaus` redraw their figures from all models.
  From .venv-moirai only `<folder>/moirai_2_small.csv` is written (raw-only rule unchanged).
- Plausibility: the pre-registered rule and the sentences of 5.6 use the 5 base models, listed in
  `RULE_MODELS` (`echo/plausibility.py`); other models (step 4: T5, Moirai) get rows of their own and change
  nothing for the 5 (`tests/test_plausibility_models.py`).
- Tests: `tests/test_per_model_files.py` (order, unknown file, registered fake model via the `register_model`
  fixture, baselines written once; slow: the new files hold the rows of the old files at `eab7fe3`, skipped if
  that commit is not in the clone); `tests/data/cli_calls.json` regenerated (paths only, see the commit).
- Dated notes in `docs/H4_design.md` and `docs/REAL_design.md` (paths only).
- Summaries, gates, verdicts, figures and the docx are identical byte for byte (`rebuild`, `check_doc_numbers`:
  753 checks, 0 differences).

## 6 Dec 2026 — plausibility: the decision rule computed in code; erratum

- The rule of plausibility B was fixed before the run on 22 Nov 2026 but existed only in that conversation;
  `docs/PLAUS_design.md` records it word for word (transcribed on 6 Dec), with the confirmation, the
  interpretation (unit = the model, as the text says: all three conditions in its 4 cells, P = 24 / 48 ×
  trough / slope; condition 1 with CI; conditions 2 and 3 reported on the mean and with CI) and an erratum.
- `plausibility_rule` (`echo/plausibility.py`) → `results/plausibility/plaus_rule.csv` (cells, models,
  extension clause; both readings; `RULE_MODELS`), rebuilt by `summaries`.
- Result, same data as on 22 Nov: no model meets the rule, in either reading, so the hypothesis is
  rejected and the extension clause is not met. Cells meeting all three conditions: 2 of 20 with CI
  (TiRex, P = 48, slope; TimesFM 2.5, P = 24, trough), 3 on the mean (also TiRex, P = 48, trough).
- Erratum: the hand evaluation of 22 Nov (and item 7 of the log of 22 Nov above, left as written) counted
  one cell, TiRex, P = 48, slope; it missed TimesFM 2.5, P = 24, trough. The verdict at the level of the
  model does not change.
- docx 5.6: the sentence „îndeplinită într-un singur caz (TiRex, P = 48, pe pantă)” is replaced by one
  generated from `plaus_rule.csv` (the rest of 5.6 unchanged); `scripts/check_doc_numbers.py` checks it
  (7 new checks: 760, 0 differences). Tests: `tests/test_plausibility_models.py` (conditions, readings,
  unit = the model, the result on the committed summary, an added model changes nothing).
