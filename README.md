# The echo of anomalies in TSFMs — POC

**The question:** if a seasonal series had an anomaly in its history, does a
Time Series Foundation Model repeat it in the forecast, at the same phase
(the "echo")?

**Method (twin series):** we generate a clean series and an identical copy with
an anomaly injected *k* periods before the forecast origin. We forecast both
with the same model. The difference between the forecasts, divided by the size
of the anomaly, is `d(h)`. The **echo** = the mean of `d` over the window where
the anomaly would repeat (1 = full copy, like seasonal naive; 0 = no trace).

## Code structure

| file | contents |
|---|---|
| `echo_poc.py` | entry point; all the commands below |
| `echo/data.py` | `make_series` (synthetic series), `inject` (the anomaly; scale `std` or robust `mad`), `make_twins` → `TwinBatch` (twins of any clean series), `layout` (where the anomaly and the echo window fall), `AnomalyConfig` + `proportional_configs`, `repair` (NaN / interpolation / seasonal imputation) |
| `echo/metrics.py` | `echo_ratio` (echo, echo_abs, control), `width_change` (width of the q0.1–q0.9 interval), `exceedance`, `bootstrap_ci`, `cluster_bootstrap_ci` (whole clusters, e.g. ISO weeks), `mean_ci_table` (`cluster=` option), `split_q` |
| `echo/baselines.py` | seasonal naive / mean / median, context parroting (`context_parrot` = the published algorithm, `context_parrot_fullP` = our variant, see below) |
| `echo/models.py` | the `Forecaster` interface and the TSFM wrappers; all return `forecast(batch_ctx, h) -> (batch, horizon, 3)` and stop if the context is longer than the model accepts |
| `echo/grid.py` | `run` (the base grid; `clean=` takes given contexts, e.g. real windows, `sd_method=` the amplitude scale), `summarize`, `add_exceedance` |
| `echo/persistence.py` | persistence vs. phase copying, patch boundaries |
| `echo/masking.py` | H3 (masking the anomaly), the cost of a false alarm |
| `echo/plausibility.py` | anomaly within / beyond the series' range, dose–response |
| `echo/real.py` | real-data pilot (`docs/REAL_design.md`): SMARD loading, holiday table, extreme-hour rule, candidate windows + exclusions, the balanced sample; experiments A and B: rows, gate, summary (cluster CIs) and verdict (σ = std; the same rule on σ = mad is reported only); its outputs go to `results/real/` (`RESULTS`) |
| `echo/paths.py` | where results and figures live: `RESULT_DIRS` + `RESULT_FILES` (file name → folder, `res_path`), `FIG_DIRS` (`fig_path`) |
| `echo/plots.py` | all figures |
| `echo/cli.py` | command-line options (`python echo_poc.py --help`) |
| `tests/test_metrics.py`, `test_baselines.py`, `test_h3_h4.py`, `test_real.py`, `test_cli.py` | unit tests, no GPU (until 6 Dec 2026 one file, `test_sanity.py`); shared fixtures in `tests/conftest.py`. Run: `python -m pytest -q` (`python -m pytest -q -rs` also shows why a test was skipped) |
| `tests/test_docs.py` | the POC docx generated into a tmp folder and checked by `check_doc_numbers.py` (0 differences, 0 numbers not covered); a number changed on purpose must be caught (exit 1, that check named); skipped if a figure is missing |
| `tests/test_cli_equivalence.py` | every command of the table below run with recorders instead of the experiment functions, models, figures and CSV reads / writes: the calls, their arguments and the CSV paths must equal `tests/data/cli_calls.json` (rewritten only on purpose: `ECHO_UPDATE_CLI_CALLS=1`) |
| `tests/test_outputs_unchanged.py` | marked `slow` (~4.5 min; skip with `python -m pytest -m "not slow"`): in a tmp copy, the CPU commands (`--concat-grid2`, `--main`, `--main2`, `--exceed`, `--parrotcorr`, `--summaries` ×3) must give the CSVs of git; byte for byte; the gates of `--h4`, `--realA`, `--realB` and the rows of `--grid2` on the baselines; a fake NaN-aware model through `--h4` and `--realB`. The `--realA` / `--realB` parts are skipped without `data/real/` |
| `scripts/fetch_smard.py` | downloads SMARD series 410 (German grid load, 5 regions, CC BY 4.0) to `data/real/` (not versioned; see `data/real/README.md`) |
| `docs/MODELS.md` | models: versions, licences, the two environments (`.venv`, `.venv-moirai`) and their lock files `requirements-lock.txt`, `requirements-lock-moirai.txt` |
| `scripts/check_doc_numbers.py` | report only: compares the numbers of the generated docx with `results/<folder>/*.csv` (every result-like number: tables, 5.1–5.7 paragraphs, the hypothesis status table, T5 sampling noise); lists differences > max(0.005, half a printed digit) (exit code 1) and the result-like numbers no check covers |
| `docs/` | `POC_ecoul_anomaliilor.docx` (POC status, in Romanian), the design documents (`H4_design.md`, `REAL_design.md`), `MODELS.md`, `LOG.md` |
| `scripts/make_doc.py` | generates `docs/POC_ecoul_anomaliilor.docx` (needs `python-docx`; `--date YYYY-MM-DD` sets the status date of the subtitle, default today); the H1, H3 and H4 tables, the false-alarm cost paragraph and the pilot sections 5.8 (experiment A) and 5.9 (experiment B, with its exploratory arm) (with their row in 6 and the limitation in 7) are read from `results/<folder>/*.csv` and `results/real/*.csv` |

Old imports still work: `from echo_poc import make_series`.

Names used in the CSVs: the repairs (`variant` in `h3*.csv`) are `untreated`
(anomaly left in place), `nan_mask`, `interp`, `seasonal` (copy of y[t−P]),
`nan_mask_center50`; `seasonal_med3` exists in `repair` but is not in the H3 run
yet. Positions in the cycle (`label` in `plausibility*.csv`): `trough`, `slope`,
`peak`. Until 2 Dec 2026 these were stored in Romanian; the CSVs were renamed
with a one-off script (`scripts/migrate_names_en.py`, removed in the cleanup; at the tag `pre-cleanup`), the numbers did not change.

## Two parroting baselines

- `context_parrot` (CSV name `context_parrot`): Zhang & Gilpin, Algorithm 1,
  exactly as published. The best match ends at L − D at the latest (no overlap
  with the last D points used as query); if what follows it is shorter than
  the horizon, it is repeated (tiled).
- `context_parrot_fullP` (CSV name `parrot_fullP`): our variant, only matches
  followed by at least one full period. Why it exists: when the original
  matches close to the forecast origin, it tiles a fragment shorter than a
  period, so its "echo" mixes two things — copying the last cycle and
  repeating a short tail. fullP always copies a whole cycle, so it is a clean
  reference for "copy the most similar past cycle" (e.g. level P: 0.06–0.10
  for fullP vs. 0.70–1.0 for the original, which tiles the raised level).

## Commands

Models are chosen with `--chronos` (the 3 Chronos models) or `--tsfm` (the 5
base ones: Bolt small, Bolt base, Chronos-2, TimesFM 2.5, TiRex). Commands
without a model work only on CSVs and need no GPU.

| command | what it does | output |
|---|---|---|
| `--plot --chronos small --kind burst --len 0.5 --period 48` | one series: forecasts, interval, `d(h)` | `figures/examples/one_*.png` |
| `--grid2 --tsfm --n 100` | anomalies proportional to P (P/4, P/2, P, level) + uncertainty | `results/grid/grid2.csv` |
| `--main2` | figures by anomaly length (from `grid2.csv`) | `figures/grid/bylen_*`, `results/grid/summary2_ci.csv` |
| `--persist --tsfm` | persistence vs. phase; offset ±3 (patch) | `results/persistence/persist_*.csv`, `figures/persistence/persist_dh*.png` |
| `--h3 --tsfm` | H3: echo after mask / interpolation / imputation; the H3 figure is redrawn from all `h3*.csv` (7 TSFMs + seasonal naive, computed on CPU as a reference) | `results/h3/h3*.csv`, `figures/h3/h3_echo_remedy.png` |
| `--maskcost --tsfm` | cost of a false alarm (3 ways of filling the gap) | `results/h3/mask_cost.csv` |
| `--t5-seeds [--seeds 0,1,2]` | Chronos T5 under several sampling seeds (same series; burst P/2 and P, 5σ, k = 1, P = 24 and 48; seed 0 = `grid2.csv`): spread of the mean echo and of a single series | `results/grid/t5_seed_variability.csv` |
| `--t5-samples` | exploratory (not pre-registered): the persistence twins through all 20 T5 sample paths; echo on the medians vs. on the sample means, spread of the paths | `results/persistence/explore_t5_samples*.csv`, `.npz`, `figures/persistence/t5_samples.png` |
| `--exceed` | plausibility A: interval exceedance (from `grid2.csv`) | `results/grid/grid2_exceed.csv`, `figures/grid/exceed_echo.png` |
| `--plaus --tsfm` | plausibility B: 8 positions × within/beyond range × drop | `results/plausibility/plausibility*.csv`, `figures/plausibility/plaus_*` |
| `--explain --tsfm small,tirex` (and `--explain --tsfm moirai --suffix _moirai` from `.venv-moirai`) | explanatory figures, each on a typical series chosen by a fixed rule (echo figure: seed 7, Bolt small echo closest to its mean; gap figure: seed 21, minimal sum of |echo − mean| over the 4 gaps for Bolt small and Moirai); forecasts saved per environment, figures drawn once all are there; `--explain` alone redraws | `results/explain/explain*.npz`, `figures/explain/explain_echo.png`, `explain_gap.png` |
| `--h4 --tsfm small,base,c2,timesfm,tirex,t5` (and `--h4 --tsfm moirai --suffix _moirai` from `.venv-moirai`) | H4: burst repeated in the last m = 1, 2, 4, 8 periods × remedy (design: `docs/H4_design.md`); gate, summary and figure from all `h4*.csv` | `results/h4/h4*.csv`, `results/h4/h4_gate.csv`, `results/h4/h4_summary.csv`, `figures/h4/h4_echo_m.png` |
| `--h4-interp --tsfm small,base,c2,tirex,t5` | exploratory (not pre-registered): H4 with our linear interpolation, m = 1 and 8 | `results/h4/explore_h4_interp*.csv` |
| `--realA` (baselines only = gate on CPU; then `--realA --tsfm small,base,c2,timesfm,tirex,t5`, and `--realA --tsfm moirai --suffix _moirai` from `.venv-moirai`) | real-data pilot, experiment A (design: `docs/REAL_design.md`): the 100 windows, burst P/2 and P × 3σ, 5σ × k = 1, 2 × σ std / mad; gate, summary with cluster CIs, verdict (std; mad reported only) and figure from all `results/real/real_A*.csv` | `results/real/`: `real_windows.csv`, `real_A*.csv`, `real_A_gate.csv`, `real_A_summary.csv`, `real_A_verdict.csv`, `real_A_verdict_mad.csv`, `real_A_group.csv` (D per σ); `figures/real/real_vs_synth.png`, `figures/real/real_B.png` |
| `--concat-grid2` | rebuild `grid2.csv` from its .venv models + the model rows of `grid2_t5.csv` and `grid2_moirai.csv` (idempotent; checks that their baseline rows equal those of `grid2.csv`) | `results/grid/grid2.csv` |
| `--parrotcorr` | TSFM echo vs. context parroting echo, series by series (from `grid2.csv`) | `results/grid/parrot_agreement.csv` |
| `--realB` (baselines only = gate B on CPU; then `--realB --tsfm small,base,c2,timesfm,tirex,t5`, and `--realB --tsfm moirai --suffix _moirai` from `.venv-moirai`) | real-data pilot, experiment B (design: `docs/REAL_design.md`, section 8 + Amendment 1): the same 100 windows, burst P/2 5σ on the last m = 1 / 8 days × remedy on day −1 (untreated, nan_mask, interp), + the exploratory arm of Amendment 2 (untreated and nan_mask at m = 2, seasonal_med3 at m = 1 and 2; 11 batches per model); gate B (exact untreated values, per-window nan_mask / seasonal_med3 values, m = 1 untreated == A window by window), summary with paired cluster-bootstrap ratios and verdict (verdict cells only), exploratory table | `results/real/real_B*.csv`, `real_B_gate.csv`, `real_B_nan_deviation.csv`, `real_B_summary.csv`, `real_B_verdict.csv`, `real_B_explore.csv` |
| `--summaries [--suffix _moirai]` | bootstrap summaries, H4 report, real-data pilot A and B reports and the H3 / persistence / plausibility / pilot figures, rebuilt from the per-series CSVs (no GPU) | `results/h3/h3_summary*.csv`, `results/plausibility/plausibility_summary.csv`, `_excluded`, `plaus_position_r2.csv`, `results/real/real_A_*.csv`, `results/real/real_B_*.csv`, `figures/h3/h3_echo_remedy.png`, `figures/persistence/persist_dh*.png`, `figures/plausibility/plaus_*.png`, `figures/real/real_vs_synth.png`, `figures/real/real_B.png` |

**Rule: summaries, gates, verdicts and exploratory tables are written only from `.venv`.** Run from
`.venv-moirai`, a command writes only the raw Moirai CSV (e.g. `results/h4/h4_moirai.csv`) and prints that
the summaries are rebuilt with `python echo_poc.py --summaries` from `.venv`; `--summaries`, `--main`,
`--main2`, `--exceed` and `--parrotcorr` stop there with exit code 1 (`raw_only()` in `echo/cli.py`,
tested in `tests/test_cli_equivalence.py`). So every summary comes from one numpy / pandas.

Figures go to subfolders of `figures/`. Versioned: only the 7 the docx embeds (6) or cites (`t5_samples.png`) (redrawn on CPU by `--main2`
and `--summaries`) and the GPU-only examples `figures/examples/one_*.png` (`--plot`); the exceptions
are in `.gitignore`. `save_fig` (`echo/plots.py`) writes fixed metadata, so the same data give
the same bytes (checked in `tests/test_outputs_unchanged.py`). Subfolders:
`grid/`, `persistence/`, `plausibility/`, `examples/`, `explain/`, `h3/`, `h4/` and `real/`.
The mapping is `FIG_DIRS` in `echo/paths.py`.

Results go to subfolders of `results/` that mirror `figures/`: `grid/`, `persistence/`,
`plausibility/`, `h3/`, `h4/`, `explain/` and `real/`. Grid v1 (`grid.csv`, `summary_ci.csv`, `--grid`,
`--main`) was removed in the cleanup and is at the git tag `pre-cleanup`. The folder of a file comes from its name
(`RESULT_FILES` in `echo/paths.py`): `res_path("h4_summary.csv")` → `results/h4/h4_summary.csv`.

Bootstrap CIs: every group gets its own seed, computed from its key (model, P,
amplitude, k, variant / label, metric), and its rows are sorted by series, so a
CI does not depend on the order of rows or groups.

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

## The hypotheses, where we stand

One sentence each; the numbers, with their confidence intervals, are in the docx
(`docs/POC_ecoul_anomaliilor.docx`, sections 5 and 6), generated from `results/` by
`scripts/make_doc.py` and checked by `scripts/check_doc_numbers.py`.

- **H1** (echo ≥ 0.3 in at least 2 TSFMs): met in two families (Chronos-Bolt, Moirai 2.0),
  for bursts of P/2 or longer.
- **H2** (the echo differs by family): yes, qualitatively: Bolt copies the phase on most
  series, Chronos-2, Moirai and T5 are bimodal, TimesFM and TiRex are the most robust.
- **H3** (masking reduces the echo by ≥ 50%): yes, where there is an echo.
- **H4** (a remedy removes the echo of single events without erasing recurring ones):
  nan_mask passes the pre-registered rule; its failures are at the models that fill the gap
  internally (TimesFM, Moirai).
- **Real-data pilot** (German grid load, SMARD): experiments A and B replicate under their
  pre-registered rules (`docs/REAL_design.md`).
