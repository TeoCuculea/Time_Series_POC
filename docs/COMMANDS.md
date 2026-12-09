# Commands

`python echo_poc.py <subcommand> [options]` (`python echo_poc.py --help`, `python echo_poc.py <subcommand> --help`).
Since 6 Dec 2026 (reorganization, step 3). **The old flags still work**: `python echo_poc.py --h4 --tsfm t5`
runs exactly the same as `python echo_poc.py h4 --tsfm t5` and prints the new form
(`tests/test_cli_equivalence.py` checks that both forms give the same calls).

Models are chosen with `--tsfm` (alone: the 5 base ones, Bolt small, Bolt base, Chronos-2, TimesFM 2.5,
TiRex; or comma-separated keys: `small`, `base`, `c2`, `timesfm`, `tirex`, `t5`, `moirai`). Commands
without a model work only on CSVs and need no GPU. Moirai runs only from `.venv-moirai`
(`docs/MODELS.md`); from there a command writes only the raw Moirai CSV and the summaries are rebuilt with
`python echo_poc.py summaries` from `.venv` (see the rule below). Every model writes its own CSV
(see "Results: one CSV per model" below), so no command needs `--suffix` or `--out` any more.

## Subcommands

| new form | old form | what it does | output |
|---|---|---|---|
| `rebuild [--fast]` | (none) | runs in order `main2`, `summaries`, `scripts/make_doc.py`, `scripts/check_doc_numbers.py`, `pytest -q -rs`; stops at the first error and prints a summary (OK, or which step failed and which were not run); `--fast` = pytest without the slow tests. CPU only, from `.venv` | everything `main2` and `summaries` write, `docs/POC_ecoul_anomaliilor.docx` |
| `demo [--seed N]` | (none) | for the presentation: one synthetic series through 3 steps, with a pause (Enter) between them: (1) one-off anomaly (m = 1), no remedy, Chronos-Bolt small; (2) the same with `nan_mask`; (3) m = 8, `nan_mask` on the most recent occurrence, Bolt small and TimesFM side by side. The H4 settings (P = 24, context 8 periods, burst P/2 at 5σ), so the echo printed for each step is shown next to the H4 row of the same series. Series 63 by default (`pick_demo_seed` in `echo/demo.py`: Bolt small m = 1 echo in the top quartile, then the TimesFM m = 8 `nan_mask` echo closest to its mean); `--seed` = another series. GPU if available, else CPU; with `MPLBACKEND=Agg` the figures are only saved (no window) | (screen), `figures/demo/demo_*.png` (versioned) |
| `baselines [--period 24]` | no command flag (`python echo_poc.py`) | the baselines on the default grid, printed | (screen) |
| `plot --tsfm small --kind burst --len 0.5 --period 48` | `--plot` | one series per model: forecasts, interval, `d(h)` | `figures/examples/one_*.png` |
| `grid2 --tsfm --n 100` (and `grid2 --tsfm moirai` from `.venv-moirai`) | `--grid2` | anomalies proportional to P (P/4, P/2, P, level) + uncertainty | `results/grid/grid2/` (`baselines.csv` + one CSV per model) |
| `main2 [--csv ...]` | `--main2` | figures by anomaly length (from `results/grid/grid2/`) | `figures/grid/bylen_*`, `results/grid/summary2_ci.csv` |
| `exceed [--csv ...]` | `--exceed` | plausibility A: interval exceedance (from `results/grid/grid2/`) | `results/grid/grid2_exceed.csv`, `figures/grid/exceed_echo.png` |
| `parrotcorr [--csv ...]` | `--parrotcorr` | TSFM echo vs. context parroting echo, series by series (from `results/grid/grid2/`) | `results/grid/parrot_agreement.csv` |
| `persist --tsfm` | `--persist` | persistence vs. phase; offset ±3 (patch); the figures are redrawn from all models (5 base, T5, Moirai: one figure each) | `results/persistence/persist_series/`, `persist_curves/`, `figures/persistence/persist_dh*.png` |
| `h3 --tsfm` | `--h3` | H3: echo after mask / interpolation / imputation; summaries and the H3 figure are redrawn from all files of `results/h3/h3/` (7 TSFMs + seasonal naive, computed on CPU as a reference) | `results/h3/h3/`, `h3_summary*.csv`, `figures/h3/h3_echo_remedy.png` |
| `maskcost --tsfm` | `--maskcost` | cost of a false alarm (3 ways of filling the gap) | `results/h3/mask_cost/` |
| `t5-seeds [--seeds 0,1,2]` | `--t5-seeds` | Chronos T5 under several sampling seeds (same series; burst P/2 and P, 5σ, k = 1, P = 24 and 48; seed 0 = the rows of `results/grid/grid2/chronos_t5_small.csv`): spread of the mean echo and of a single series | `results/grid/t5_seed_variability.csv` |
| `t5-samples` | `--t5-samples` | exploratory (not pre-registered): the persistence twins through all 20 T5 sample paths; echo on the medians vs. on the sample means, spread of the paths | `results/persistence/explore_t5_samples*.csv`, `.npz`, `figures/persistence/t5_samples.png` |
| `plaus --tsfm` | `--plaus` | plausibility B: 8 positions × within/beyond range × drop; the pre-registered rule (`docs/PLAUS_design.md`, computed by `plausibility_rule` into `plaus_rule.csv`) uses the 5 base models (`RULE_MODELS` in `echo/plausibility.py`); other models (T5, Moirai: `plaus --tsfm t5`, and `plaus --tsfm moirai` from `.venv-moirai`) get rows of their own, in `plaus_rule.csv` as `reported_cell` / `reported_model` (not in the verdict; note 5 of the design). T5 samples, so its clean batch and each variant go in separate calls of 100 series (the same random draws per twin pair) | `results/plausibility/plausibility/`, `plausibility_summary.csv`, `_excluded`, `plaus_position_r2.csv`, `plaus_rule.csv`, `figures/plausibility/plaus_*` |
| `explain --tsfm small,tirex` (and `explain --tsfm moirai` from `.venv-moirai`) | `--explain` | explanatory figures, each on a typical series chosen by a fixed rule (echo figure: seed 7, Bolt small echo closest to its mean; gap figure: seed 21, minimal sum of \|echo − mean\| over the 4 gaps for Bolt small and Moirai); forecasts saved per environment (`explain_moirai.npz` when every model is a `.venv-moirai` one), figures drawn once all are there; `explain` alone redraws | `results/explain/explain*.npz`, `figures/explain/explain_echo.png`, `explain_gap.png` |
| `h4 --tsfm small,base,c2,timesfm,tirex,t5` (and `h4 --tsfm moirai` from `.venv-moirai`) | `--h4` | H4: burst repeated in the last m = 1, 2, 4, 8 periods × remedy (design: `docs/H4_design.md`); without `--tsfm` the baselines only = the gate on CPU; gate, summary and figure from all files of `results/h4/h4/` | `results/h4/h4/`, `h4_gate.csv`, `h4_summary.csv`, `figures/h4/h4_echo_m.png` |
| `h4-interp --tsfm small,base,c2,tirex,t5` | `--h4-interp` | exploratory (not pre-registered): H4 with our linear interpolation, m = 1 and 8 | `results/h4/explore_h4_interp/` |
| `real-a` (baselines only = gate on CPU; then `real-a --tsfm small,base,c2,timesfm,tirex,t5`, and `real-a --tsfm moirai` from `.venv-moirai`) | `--realA` | real-data pilot, experiment A (design: `docs/REAL_design.md`): the 100 windows, burst P/2 and P × 3σ, 5σ × k = 1, 2 × σ std / mad; gate, summary with cluster CIs, verdict (std; mad reported only) and figure from all files of `results/real/real_A/`; exploratory (not pre-registered): the class of each TSFM at the thresholds 0.2 / 0.3 / 0.4, H1 (`summary2_ci.csv`, P = 24 and 48) and pilot A (σ std and mad), with the counts (`threshold_sensitivity` in `echo/real.py`; the verdicts stay at 0.3) | `results/real/`: `real_windows.csv`, `real_A/`, `real_A_gate.csv`, `real_A_summary.csv`, `real_A_verdict.csv`, `real_A_verdict_mad.csv`, `real_A_group.csv` (D per σ), `threshold_sensitivity.csv` (exploratory); `figures/real/real_vs_synth.png`, `figures/real/real_B.png` |
| `real-b` (baselines only = gate B on CPU; then `real-b --tsfm small,base,c2,timesfm,tirex,t5`, and `real-b --tsfm moirai` from `.venv-moirai`) | `--realB` | real-data pilot, experiment B (design: `docs/REAL_design.md`, section 8 + Amendment 1): the same 100 windows, burst P/2 5σ on the last m = 1 / 8 days × remedy on day −1 (untreated, nan_mask, interp), + the exploratory arm of Amendment 2 (untreated and nan_mask at m = 2, seasonal_med3 at m = 1 and 2; 11 batches per model); gate B (exact untreated values, per-window nan_mask / seasonal_med3 values, m = 1 untreated == A window by window), summary with paired cluster-bootstrap ratios and verdict (verdict cells only), exploratory table | `results/real/real_B/`, `real_B_gate.csv`, `real_B_nan_deviation.csv`, `real_B_summary.csv`, `real_B_verdict.csv`, `real_B_explore.csv` |
| `summaries` | `--summaries` | bootstrap summaries, H4 report, real-data pilot A and B reports and the H3 / persistence / plausibility / pilot figures, rebuilt from the per-model CSVs (no GPU); one call does all models | `results/h3/h3_summary*.csv`, `results/plausibility/plausibility_summary.csv`, `_excluded`, `plaus_position_r2.csv`, `plaus_rule.csv`, `results/real/real_A_*.csv`, `results/real/threshold_sensitivity.csv` (exploratory), `results/real/real_B_*.csv`, `figures/h3/h3_echo_remedy.png`, `figures/persistence/persist_dh*.png`, `figures/plausibility/plaus_*.png`, `figures/real/real_vs_synth.png`, `figures/real/real_B.png` |

With several old command flags at once, the old form runs one command, in this order: `--main2`,
`--exceed`, `--parrotcorr`, `--summaries`, `--t5-samples`, `--t5-seeds`, `--explain`,
`--h4-interp`, `--h4`, `--realA`, `--realB`, `--grid2`, `--persist`, `--h3`, `--plaus`, `--maskcost`,
`--plot` (`PRECEDENCE` in `echo/cli.py`); the printed new form names that one.

## Options (every subcommand)

| option | meaning |
|---|---|
| `--tsfm [KEYS]` | TSFMs, comma-separated (`small`, `base`, `c2`, `timesfm`, `tirex`, `t5`, `moirai`); alone = the 5 base ones |
| `--chronos [KEYS]` | **deprecated alias**, kept so old command lines run unchanged: the Chronos models (`small`, `base`, `c2`); alone = all 3, the same models as `--tsfm small,base,c2` |
| `--csv` | input for `main2` / `exceed` / `parrotcorr`: a folder of per-model CSVs or one CSV (default `results/grid/grid2/`) |
| `--out` | no longer used (since 6 Dec 2026, step 3b c): ignored, with a message |
| `--n` | series per combination (default 100) |
| `--seeds` | sampling seeds for `t5-seeds` (default `0,1,2`; 0 = the grid2 rows) |
| `--period` | period for `plot` and `baselines` (default 24) |
| `--seed` | series seed for `plot` (default 0) / `explain` (default: the typical series) / `demo` (default 63) |
| `--kind`, `--amp`, `--len`, `--only` | `plot`: anomaly kind (spike / burst / level), amplitude in std devs, length as a fraction of P, only these model names |
| `--suffix` | no longer used (since 6 Dec 2026, step 3b c): each model writes its own file (e.g. `results/h3/h3/moirai_2_small.csv`); ignored, with a message |

## Results: one CSV per model

Since 6 Dec 2026 (reorganization, step 3b c) every experiment keeps its per-series rows in a folder, one
file per model, plus `baselines.csv` (the CPU baselines, where the experiment has them):

| experiment | folder |
|---|---|
| grid2 | `results/grid/grid2/` |
| H3 | `results/h3/h3/` |
| mask cost | `results/h3/mask_cost/` |
| H4 | `results/h4/h4/` |
| H4, exploratory interpolation | `results/h4/explore_h4_interp/` |
| persistence | `results/persistence/persist_series/`, `persist_curves/` |
| plausibility B | `results/plausibility/plausibility/` |
| real-data pilot A, B | `results/real/real_A/`, `real_B/` |

File names: `baselines.csv` and `<model>.csv` with the model's CSV name (`chronos_bolt_small.csv`, ...,
`moirai_2_small.csv`; `docs/MODELS.md`). The summaries, gates, verdicts and figures stay where they were,
next to the folder (e.g. `results/h4/h4_gate.csv`). The files are read in a fixed order: `baselines.csv`,
then the models in the order of the registry (`MODELS` in `echo/models.py`), whatever the folder holds;
`read_grid2` (`echo/grid.py`) puts the grid2 rows back in the order of the old `grid2.csv`. A file in such a
folder that is neither `baselines.csv` nor a model of the registry stops the run with a message naming it.
A run writes its models' files; with baselines (from `.venv`), `baselines.csv` is written once and a later
run must give the same baseline rows, or it stops (this replaces the check of the removed `concat-grid2`).
`MODEL_DIRS`, `read_results`, `write_results` in `echo/paths.py`; the old files (`h4.csv`, `h4_moirai.csv`,
...) were split by `scripts/migrate_one_csv_per_model.py` and are in git history up to commit `eab7fe3`.

## Rule: summaries only from `.venv`

Summaries, gates, verdicts and exploratory tables are written only from `.venv`. Run from
`.venv-moirai`, a command writes only the raw Moirai CSV (e.g. `results/h4/h4/moirai_2_small.csv`) and prints that
the summaries are rebuilt with `python echo_poc.py summaries` from `.venv`; `summaries`, `main2`,
`exceed`, `parrotcorr` and `rebuild` stop there with exit code 1 (`raw_only()` in `echo/cli.py`,
tested in `tests/test_cli_equivalence.py`). So every summary comes from one numpy / pandas.

## Outputs: names and conventions

Names used in the CSVs: the repairs (`variant` in `results/h3/h3/`) are `untreated`
(anomaly left in place), `nan_mask`, `interp`, `seasonal` (copy of y[t−P]),
`nan_mask_center50`; `seasonal_med3` exists in `repair` but is not in the H3 run
yet. Positions in the cycle (`label` in `results/plausibility/plausibility/`): `trough`, `slope`,
`peak`. Until 2 Dec 2026 these were stored in Romanian; the CSVs were renamed
with a one-off script (`scripts/migrate_names_en.py`, removed in the cleanup; at the tag `pre-cleanup`), the numbers did not change.

### Two parroting baselines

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

Bootstrap CIs: every group gets its own seed, computed from its key (model, P,
amplitude, k, variant / label, metric), and its rows are sorted by series, so a
CI does not depend on the order of rows or groups.
