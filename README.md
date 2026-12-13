# The echo of anomalies in TSFMs — POC

**The question:** if a seasonal series had an anomaly in its history, does a
Time Series Foundation Model repeat it in the forecast, at the same phase
(the "echo")?

**Method (twin series):** we generate a clean series and an identical copy with
an anomaly injected *k* periods before the forecast origin. We forecast both
with the same model. The difference between the forecasts, divided by the size
of the anomaly, is `d(h)`. The **echo** = the mean of `d` over the window where
the anomaly would repeat (1 = full copy, like seasonal naive; 0 = no trace).

## Three recipes

`python` below is `.venv\Scripts\python.exe` unless said otherwise (environments: `docs/MODELS.md`).
Every command, its options, outputs and old flag: `docs/COMMANDS.md`.

**1. Rebuild everything, no GPU** (figures, summaries, docx, number checks, tests; stops at the first error):

```
python echo_poc.py rebuild          # --fast: skip the slow tests
```

**2. Run an experiment on GPU** (one line per experiment; then `python echo_poc.py summaries` from `.venv`):

```
python echo_poc.py grid2 --tsfm --n 100
python echo_poc.py persist --tsfm
python echo_poc.py h3 --tsfm
python echo_poc.py maskcost --tsfm
python echo_poc.py plaus --tsfm
python echo_poc.py h4 --tsfm small,base,c2,timesfm,tirex,t5
python echo_poc.py h4-interp --tsfm small,base,c2,tirex,t5
python echo_poc.py t5-seeds
python echo_poc.py t5-samples
python echo_poc.py explain --tsfm small,tirex
python echo_poc.py real-a --tsfm small,base,c2,timesfm,tirex,t5
python echo_poc.py real-b --tsfm small,base,c2,timesfm,tirex,t5
```

Moirai runs from `.venv-moirai` and writes only its raw CSV (summaries are written only from `.venv`):

```
.venv-moirai\Scripts\python.exe echo_poc.py h4 --tsfm moirai
.venv-moirai\Scripts\python.exe echo_poc.py real-a --tsfm moirai
.venv-moirai\Scripts\python.exe echo_poc.py real-b --tsfm moirai
.venv-moirai\Scripts\python.exe echo_poc.py grid2 --tsfm moirai
python echo_poc.py summaries
```

The real-data pilot needs `data/real/` (not versioned): `python scripts/fetch_smard.py`. Without `--tsfm`,
`h4`, `real-a` and `real-b` run only the baselines = the gate, on CPU.

**3. Look at one series** (forecasts, interval and `d(h)` per model → `figures/examples/one_*.png`):

```
python echo_poc.py plot --tsfm small,tirex --kind burst --len 0.5 --period 48 --seed 3
```

The old flags (`--h4`, `--realB`, ...) still work and print the new form.

## Folder structure

```
echo_poc.py            entry point (echo/cli.py)
echo/                  the code
  data.py              synthetic series, anomaly injection, twins, repairs
  metrics.py           echo, interval width, exceedance, bootstrap / cluster-bootstrap CIs
  baselines.py         seasonal naive / mean / median, context parroting
  models.py            the Forecaster interface, the TSFM wrappers and the model registry (MODELS)
  grid.py              the base grid (synthetic or given contexts, e.g. real windows)
  persistence.py       persistence vs. phase copying
  masking.py           H3 (masking), the cost of a false alarm
  plausibility.py      anomaly within / beyond the series' range
  real.py              real-data pilot (SMARD): windows, experiments A and B, gates, verdicts
  paths.py             where results and figures live (RESULT_DIRS, FIG_DIRS, res_path, fig_path;
                       MODEL_DIRS, read_results, write_results: one CSV per model)
  plots/               all figures, one module per experiment (common.py: save_fig with fixed metadata,
                       same data -> same bytes; colours; model styles)
  cli.py               subcommands, old-flag aliases, rebuild
results/<folder>/      summaries + per-experiment folders with one CSV per model (+ baselines.csv):
                       grid, persistence, plausibility, h3, h4, explain, real
figures/<folder>/      the same folders + examples, demo; versioned: the 7 docx figures, examples/one_*.png,
                       examples/real_monitoring_example.png and demo/demo_*.png
scripts/               make_doc.py (the docx), check_doc_numbers.py (docx numbers vs. CSVs), fetch_smard.py,
                       plot_real_example.py (SMARD figure for the presentation, not in the docx)
docs/                  the docx (Romanian), design documents, COMMANDS.md, MODELS.md, LOG.md
tests/                 unit tests (no GPU), CLI equivalence, docx checks, slow byte-for-byte output tests
data/real/             SMARD downloads (local only; data/real/README.md: source and licence)
```

The folder of a results file comes from its name (`RESULT_FILES` in `echo/paths.py`); the per-series rows are
one CSV per model, e.g. `results/h4/h4/tirex.csv` (`docs/COMMANDS.md`, "Results: one CSV per model"). Grid v1 was removed in the
cleanup and is at the git tag `pre-cleanup` (`docs/LOG.md`).

## Tests

```
python -m pytest -q                  # all (the slow ones take ~5 min)
python -m pytest -q -m "not slow"    # without the byte-for-byte output tests
python -m pytest -q -rs              # also shows why a test was skipped (e.g. no data/real/)
```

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

## Documents

- [docs/COMMANDS.md](docs/COMMANDS.md): every command, options, outputs, old flags, CSV names and conventions
- [docs/MODELS.md](docs/MODELS.md): models, versions, licences, the two environments and their lock files
- [docs/LOG.md](docs/LOG.md): the step-by-step log (question → what was run → what came out)
- [docs/H4_design.md](docs/H4_design.md), [docs/REAL_design.md](docs/REAL_design.md): pre-registered designs
- `docs/POC_ecoul_anomaliilor.docx`: POC status (Romanian)
