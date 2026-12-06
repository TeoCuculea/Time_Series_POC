# H4 design: one-off vs. recurrent anomaly (proposal, nothing run yet)

**H4:** a good remedy removes the echo of a one-off event but keeps a recurrent one.
**Question:** does a remedy that removes the echo at m = 1 also destroy the good echo at m = 8?

## 1. The repeated anomaly and the context

- **Anomaly:** the same one as everywhere else, burst P/2 at 5σ, offset P/5, horizon P.
- **Occurrences:** it appears in the last m periods, always at the same phase:
  start_j = C − j·P + offset, for j = 1..m (j = 1 = the most recent).
- **Values of m (4):** 1 (one-off), 2, 4, 8 (every period of the context, i.e. part of the pattern).
- **Amplitude:** σ is computed once, on the clean series. Every occurrence is the same
  `inject(clean, start_j, ...) − clean` added to the clean series. If the occurrences were
  injected one after another, the std would grow after the first one and the later ones
  would come out larger.
- **Context: C = 8P (192 steps at P = 24, 384 at P = 48), as in grid2.**
  - m = 8 then fills every period (start_8 = offset ≥ 0).
  - seasonal_med3 needs 3 periods before the last occurrence (7P + offset ≥ 3P), so it fits.
  - m = 1 with no remedy is exactly the grid2 cell (burst P/2, 5σ, k = 1), and m = 1 with
    nan_mask is exactly the h3.csv cell (nan_mask, amp 5, k = 1): two built-in checks,
    per series.
- **Context limits** (`check_context` in echo/models.py):

  | model | limit | 8P at P = 48 | longest possible at P = 48 |
  |---|---|---|---|
  | Chronos T5 | 512 steps | 384 ok | 10P = 480 |
  | TimesFM 2.5 | compiled max_context 512 | 384 ok | 10P = 480 |
  | Moirai 2.0 | 512 patches × 16 = 8192 steps | 24 patches ok | — |
  | Chronos-Bolt | 2048 | ok | — |
  | Chronos-2 | 8192 | ok | — |
  | TiRex | 2016 | ok | — |

  8P fits everywhere. More than 10P would not fit T5 / TimesFM at P = 48 (11P = 528 > 512).

## 2. Clean twin and denominator

- **Clean twin:** the same series with no occurrence and no repair, as in H3. We want to
  know what the forecast contains compared with a world without the event; at m = 8 that is
  the pattern we want kept.
- **Denominator:** the mean deviation of ONE occurrence (the most recent one), as in
  `make_twins`. echo = 1 means the forecast copies one whole occurrence, so the ideal at
  m = 8 is ≈ 1. All occurrences have the same absolute shape, so it does not matter which
  one is used.
- **Window:** the echo window [offset, offset + L) is the same for every m (same phase).
  The control (mean |d| outside the window) is reported as well.

## 3. Remedies (on the most recent occurrence only)

The simulated detector flags the last occurrence even at m = 8, where it is part of the
pattern. That is the worst case for the remedy: a false alarm on a recurrent event.

- **untreated:** reference.
- **nan_mask:** [start_1, start_1 + L) becomes NaN.
- **seasonal_med3:** each point of occurrence 1 is replaced by the median of the same phase
  in periods 2, 3, 4. This matters when the earlier periods contain the anomaly too:
  - m = 1: all 3 periods clean → the occurrence disappears (only the median's noise remains).
  - m = 2: 1 of 3 anomalous → occurrence 1 disappears, but **occurrence 2 stays, at k = 2**;
    the echo becomes the model's k = 2 echo.
  - m = 4, 8: all 3 anomalous → the median is the anomaly itself; the repair changes almost
    nothing.

  seasonal_med3 is therefore a recurrence detector (majority vote, 2 of 3; it switches at
  m = 3). On real data it works only if the 3 periods before a one-off event are clean.

**Baselines and NaN:**
- mean / median become nanmean / nanmedian (identical results without NaN, so grid2 does
  not change; checked with the harness).
- naive and both parroting variants get the NaN filled with the value at the same phase one
  period earlier. This rule is ours, not the paper's.

## 4. Theoretical baseline values (correctness test)

| baseline | remedy | m = 1 | m = 2 | m = 4 | m = 8 |
|---|---|---|---|---|---|
| naive | untreated | 1 | 1 | 1 | 1 |
| naive | nan_mask | 0 | 1 | 1 | 1 |
| naive | seasonal_med3 | ≈ 0 | ≈ 0 | ≈ 1 | ≈ 1 |
| mean (8 periods) | untreated | 1/8 | 2/8 | 4/8 | 1 |
| mean | nan_mask (nanmean, 7) | ≈ 0 | ≈ 1/7 | ≈ 3/7 | ≈ 1 |
| mean | seasonal_med3 | ≈ 0 | ≈ 1/8 | ≈ 4/8 | ≈ 1 |
| median (8, mean of 4th and 5th) | untreated | ≈ 0.01 (grid2: 0.009) | ≈ 0 | ≈ 0.5 | ≈ 1 |
| median | nan_mask (7) | ≈ 0 | ≈ 0 | ≈ 0 (3 of 7) | ≈ 1 |
| median | seasonal_med3 | ≈ 0 | ≈ 0 | ≈ 0.5 | ≈ 1 |
| parrot / parrot_fullP | untreated | 0.20 / 0.15 (P = 24), 0.17 / 0.14 (P = 48), from grid2 | rises | rises | ≈ 1 (≥ 0.9) |

- "≈" = noise-level differences: < 0.02 for naive and mean, < 0.05 for median.
- Parroting at m = 2 and 4 has no closed form: fullP = P(the match falls in one of the last
  m periods). At m = 8 every in-phase match contains the event.

**Gate:** if a baseline falls outside these tolerances, or m = 1 does not reproduce
grid2 / h3 per series, stop before the GPU.

## 5. Decision rule (fixed before the run)

Per TSFM × P × remedy (nan_mask, seasonal_med3). E_m = mean echo over 100 series; 95%
bootstrap CI with `group_seed` (5000 resamples).

- **F, "filters the one-off event":** the CI of E1(remedy) lies inside [−0.15; 0.15]. This
  also catches overshoot (negative echo, as with Moirai).
- **K, "keeps the good pattern":**
  - applies only if E8(untreated) ≥ 0.5; otherwise the model does not copy the pattern even
    without a remedy, and the cell is "n/a";
  - holds if the lower CI bound of E8(remedy) / E8(untreated) ≥ 0.8 (paired bootstrap, same series).
- **The verdict is given for each remedy separately.** There is no joint "H4 confirmed if at
  least one remedy is good".
- **Main question: does nan_mask destroy the good pattern?**
  - Yes if K fails in at least half of the model × P cells where F holds and K applies.
  - No if K holds in more than half of them.
  - The cells where F fails, or K is n/a, are listed, not counted.
- **seasonal_med3 is reported separately,** with the same F / K per cell. On synthetic data it
  passes K by construction: at m ≥ 4 the 3 earlier periods hold the anomaly, so the median
  is the anomaly and the repair is ≈ identity. Its informative parts are F at m = 1 and the
  m = 2 case (the occurrence at k = 2 remains).
- **E8(untreated) is reported for every model, with its CI,** also where K does not apply
  (E8 < 0.5): this says whether the model copies a recurrent pattern at all.
- **Descriptive, no threshold:**
  - "ideal model without a remedy" = E1 ≤ 0.1 and E8 ≥ 0.7;
  - the curves at m = 2, 4;
  - the control.

**nan_mask is not native NaN for every model** (column `nan_handling` in h4_summary,
3 values):
- `native`: Chronos-Bolt, Chronos-2, Chronos T5, TiRex (the model receives the missing values);
- `causal_mean_fill`: Moirai (the uni2ts wrapper fills NaN with the causal mean and passes
  the observed-value mask);
- `linear_interp`: TimesFM (it interpolates the gap linearly inside; verified, see NOTES.md).
  For TimesFM, nan_mask is the same remedy as our linear interpolation.

Baselines get `nan_handling` = `seasonal_fill` (naive, parroting) or `nan_aware`
(nanmean / nanmedian).

## 6. Models and time

- **Models:**
  - 7 TSFMs: Bolt small, Bolt base, Chronos-2, TimesFM 2.5, TiRex, Chronos T5 small, and
    Moirai 2.0 small (separately in .venv-moirai, `--suffix _moirai`, then concatenated);
  - 5 baselines: naive, mean, median, context_parrot, parrot_fullP.
- **Volume:** per model and P, 13 calls of 100 series (1 clean + 4 m × 3 remedies); 26 calls
  per model, about half of grid2 (50).
- **T5:**
  - grid2 took 1.3 min (P = 24) + 3.4 min (P = 48) for 25 calls each, so H4 ≈ 2.5 min;
  - same batches of 100 and max_seqs = 600, so the peak stays at ~6.8 GB, with no new memory risk;
  - T5 has never run with NaN: a check first on 20 masked series (finite output);
  - the first call is timed, and the run stops if it takes > 2× the estimate.
- **Bolt / Chronos-2 / TimesFM / TiRex:** 0.5–1.5 s per call, < 1 min each, plus ~20–30 s loading.
- **Moirai:** ~1 min.
- **Baselines (CPU):** ~1–2 min.
- **Total ≈ 10–12 min.**

## 7. Outputs (after confirmation)

- `results/h4.csv` (per series), `results/h4_summary.csv` (E_m, CIs, F / K / good).
- Figure: echo(m) curves per model, panels remedy × P, in `figures/h4/`.
- Code: new module `echo/recurrence.py` (`h4_test`, `h4_summary`) and the `--h4` option;
  tests for σ constant across occurrences, m = 1 equal to `make_twins`, and the
  theoretical naive / mean values.

## Amendment 1 (before any TSFM run) — 2 Dec 2026

**Cause.** A derivation mistake in the theoretical table (section 4). The rows that
contain a median were written as if the median of the clean values were exactly the clean
value. In fact, when some of the periods hold the anomaly, the median is an **order statistic
of the remaining noise** (sd 0.1), which is biased upward. The gate, run on the baselines
only (CPU, no TSFM), failed on naive × seasonal_med3 at m = 2 (0.028 / 0.027 vs. "≈ 0 ±
0.02"); the bias is exactly the one computed below.

**New expected values** for every row with a median, = 0.1 · E[relevant order statistic] /
injected deviation. The closed form assumes the bump is far above the noise. Expected
order statistics of standard normals: E[Z(5:7)] = 0.3527, E[Z(4:6)] = 0.2016,
E[Z(5:6)] = 0.6418, E[max of 4] = 1.0294, E[max of 2] = 1/√π = 0.5642.
0.1 · mean(1 / injected deviation) = 0.0495 (P = 24), 0.0515 (P = 48).

| row | m | relevant statistic | closed form (P = 24 / 48) | expected (Monte Carlo, P = 24 / 48) |
|---|---|---|---|---|
| median × untreated | 1 | mean of ranks 4, 5 of 7 clean | 0.0087 / 0.0091 | 0.0087 / 0.0086 |
| | 2 | mean of ranks 4, 5 of 6 clean | 0.0209 / 0.0217 | 0.0205 / 0.0204 |
| | 4 | (max of 4 clean + min of 4 anomalous) / 2: noise terms cancel | 0.5 | 0.5000 / 0.5000 |
| | 8 | all 8 shifted by the bump | 1 | 1.0000 / 1.0000 |
| median × nan_mask (7 periods) | 1 | rank 4 of 7 clean | 0 | 0.0000 / 0.0000 |
| | 2 | rank 4 of 6 clean | 0.0100 / 0.0104 | 0.0099 / 0.0098 |
| | 4 | max of 4 clean | 0.0510 / 0.0531 | 0.0491 / 0.0489 |
| | 8 | median of 7 anomalous | 1 | 1.0000 / 1.0000 |
| median × seasonal_med3 | 1 | median of 3 clean in period 1, then median of 8: symmetric | 0 | 0.0000 / 0.0000 |
| | 2 | no simple closed form | — | 0.0144 / 0.0143 |
| | 4 | no simple closed form | — | 0.5046 / 0.5046 |
| | 8 | all shifted | 1 | 1.0000 / 1.0000 |
| naive × seasonal_med3 | 1 | median of 3 clean − clean value | 0 | 0.0000 / 0.0000 |
| | 2 | max of 2 clean − clean value | 0.0280 / 0.0291 | 0.0274 / 0.0272 |
| | 4, 8 | bump + median of 3 noise − noise | 1 | 1.0000 / 1.0000 |

The Monte Carlo (`median_theory_mc` in `echo/recurrence.py`, seed 0, 4000 draws per series)
uses no model and none of the H4 code paths:
- only Gaussian noise (sd 0.1) per period and phase point;
- the real Hann bump of each of the 100 series (5σ of that series);
- the remedy written again with plain medians.

It also covers the edges of the window, where the bump is comparable to the noise. That is
why it is slightly below the closed form for "max of 4" and "max of 2". **The gate uses the
Monte Carlo values.**

**Tolerance** for these rows: ±0.01 around the expected value. The other tolerances (naive
and mean rows without a median: 0.02; parroting at m = 8: ≥ 0.9) and the per-series
identity checks against grid2 / h3 do not change.

**The decision rule F / K (section 5) does NOT change.**

## Exploratory, added after the H4 results, not pre-registered — 2 Dec 2026

**Question:** nan_mask kept the pattern for the 5 models that receive NaN natively (K ratio
0.92–1.00), but not for TimesFM (0.54 / 0.74) and Moirai (0.61 / 0.14). These two fill the
gap themselves: TimesFM with a straight line, Moirai with the causal mean. Is the loss due
to the **filling** or to the **model**?

**Test:**
- the 5 native-NaN models (Bolt small, Bolt base, Chronos-2, TiRex, Chronos T5);
- the remedy `interp`: our linear interpolation on the most recent occurrence, the same
  straight line TimesFM draws inside;
- m = 1 and m = 8, P = 24 and 48, 100 series;
- reported: E1(interp), and E8(interp) / E8(untreated) with a paired bootstrap 95% CI.

Command: `--h4-interp --tsfm small,base,c2,tirex,t5` → `results/explore_h4_interp*.csv`.
Descriptive only: **no decision rule.**

**Results (2 Dec 2026, `results/explore_h4_interp_summary.csv`):**

| model | P | E1(interp) [95% CI] | E8(interp) / E8(untreated) [95% CI] | with nan_mask (H4) |
|---|---|---|---|---|
| Chronos-Bolt small | 24 / 48 | 0.02 [−0.01; 0.05] / 0.03 [0.00; 0.06] | 0.74 [0.72; 0.76] / 0.26 [0.20; 0.32] | 0.98 / 0.92 |
| Chronos-Bolt base | 24 / 48 | 0.05 [0.02; 0.08] / 0.05 [0.02; 0.09] | 0.72 [0.69; 0.74] / 0.41 [0.35; 0.47] | 0.97 / 0.96 |
| Chronos-2 | 24 / 48 | 0.03 [0.01; 0.06] / 0.02 [−0.03; 0.06] | 0.25 [0.17; 0.32] / 0.17 [0.08; 0.27] | 0.99 / 0.99 |
| TiRex | 24 / 48 | −0.01 [−0.03; 0.01] / 0.14 [0.08; 0.21] | 0.84 [0.82; 0.87] / 0.05 [−0.03; 0.13] | 0.98 / 1.00 |
| Chronos T5 small | 24 / 48 | 0.02 [−0.01; 0.04] / 0.01 [−0.01; 0.03] | 0.62 [0.54; 0.70] / 0.85 [0.81; 0.89] | 1.00 / 0.99 |

**Reading:**
- With the same straight-line filling that TimesFM does inside, the five native-NaN models
  also lose a large part of the recurrent pattern (ratio 0.05–0.85, instead of 0.92–1.00
  with NaN).
- The loss of TimesFM (0.54 / 0.74) is therefore consistent with the filling, not with the
  model. The filling replaces the most recent occurrence by a line, so the model sees a
  pattern that skips one period. With NaN, the model knows the value is missing and uses
  the other 7 occurrences.
- For Moirai (causal mean, not a line) this test is indirect.
- Descriptive only; not part of the pre-registered verdict.

## Note — 6 Dec 2026 (organization only; the text above is unchanged)

The result files moved to subfolders of `results/` (`git mv`, contents unchanged; mapping in
`echo/paths.py`). The paths named above are now:

| path in the text above | path now |
|---|---|
| `results/h4.csv` (+ `h4_moirai.csv`) | `results/h4/h4.csv` (+ `results/h4/h4_moirai.csv`) |
| `results/h4_summary.csv`, `results/h4_gate.csv` | `results/h4/h4_summary.csv`, `results/h4/h4_gate.csv` |
| `results/explore_h4_interp*.csv` | `results/h4/explore_h4_interp*.csv` |
| `results/explore_h4_interp_summary.csv` | `results/h4/explore_h4_interp_summary.csv` |
| `results/grid2.csv`, `results/h3*.csv` (references of the gate) | `results/grid/grid2.csv`, `results/h3/h3*.csv` |
| `NOTES.md` | `docs/MODELS.md` (moved the same day, step 2) |

## Note — 6 Dec 2026, one CSV per model (organization only; the text above is unchanged)

The per-series results are now one CSV per model in a folder (reorganization step 3b c,
`scripts/migrate_one_csv_per_model.py`; every row copied as text, none recomputed). The paths named
above are now:

| path in the text above (or in the note above) | path now |
|---|---|
| `results/h4.csv`, `results/h4/h4.csv` | `results/h4/h4/baselines.csv` + `results/h4/h4/<model>.csv` (one per TSFM) |
| `h4_moirai.csv`, `results/h4/h4_moirai.csv` | `results/h4/h4/moirai_2_small.csv` |
| `results/explore_h4_interp*.csv`, `results/h4/explore_h4_interp*.csv` | `results/h4/explore_h4_interp/<model>.csv` |
| `results/grid2.csv`, `results/grid/grid2.csv` (gate reference) | `results/grid/grid2/baselines.csv` + `<model>.csv` |
| `results/h3*.csv`, `results/h3/h3*.csv` (gate reference) | `results/h3/h3/<model>.csv` |

Section 6 ("separately in .venv-moirai, `--suffix _moirai`, then concatenated"): Moirai is now run with
`h4 --tsfm moirai` from .venv-moirai and writes `results/h4/h4/moirai_2_small.csv`; `--suffix` is no longer
needed (ignored, with a message), and the gate, summary and figure read all files of `results/h4/h4/`, in a
fixed order (baselines, then the models in the order of the registry). Summary, gate and figure are
identical byte for byte to those before the change.
