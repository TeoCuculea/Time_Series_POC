# B1 (exploratory): the cost of a false alarm on real data

Written 13 Dec 2026, before any run. Branch `explore-b1-false-alarm` only: not part of the POC, not in the
docx, not in `scripts/check_doc_numbers.py`; `main` is not touched. No verdict thresholds: exploratory.

## 1. Question
How much does a remedy damage the forecast when it is applied to a NORMAL segment (the detector is wrong),
on the real data of the pilot?

## 2. Data and the false alarm
- The same 100 windows as pilot A (`results/real/real_windows.csv`; rebuilt from `data/real/` with
  `select_windows(candidate_windows(...), seed=0)` and checked row by row against that CSV); the clean
  context (8 days = 192 h), no anomaly injected; the forecast day (24 h) is the real day after the origin.
- The false alarm: the segment the pilot's anomaly would have taken, burst P/2 on day −1 = hours 05–16
  (L = 12, context positions 173–184; `real_B_layout()`, `starts[0]`), is flagged and "repaired" with
  `repair()` (`echo/data.py`), 3 remedies:
  - `nan_mask` (the 12 hours become NaN),
  - `interp` (straight line between hours 04 and 17 of day −1),
  - `seasonal_med3` (per hour, the median of days −2, −3, −4).
- Reference: the same context, untreated.

## 3. Models and calls
- The 7 TSFMs: Chronos-Bolt small / base, Chronos-2, TiRex, TimesFM 2.5, Chronos T5 small (`.venv`),
  Moirai 2 small (`.venv-moirai`, raw per-window CSV only; summary and figure from `.venv`).
- Baselines for the gate: `seasonal_naive` (NaN filled from the previous day) and `seasonal_median`
  (nanmedian), from `h4_baselines(24)`.
- 4 calls of 100 windows per model (untreated + 3 remedies), each a separate call of the same size. For T5
  this is the usual convention (seed 0 reset at every call), so the remedy and the reference get the same
  sampling draws.

## 4. Measures
Per window: MAE = mean |median forecast − real value| over the hours of the forecast day.
- **Main:** cost = mean MAE(remedy) / mean MAE(untreated) − 1, per model × remedy, MAE over the 24 h
  (means over the 100 windows: a ratio of means).
- **Secondary:**
  - the same cost with the MAE only on hours 05–16 of the forecast day (the phase of the repaired segment),
    and separately only on the other 12 hours;
  - the change of the 10–90% interval width: mean W(remedy) / mean W(untreated) − 1, W = mean (q0.9 − q0.1)
    over the 24 h; TSFMs only (the baselines have no quantiles).
- **CI 95%:** cluster bootstrap (cluster = ISO week of the origin), paired (the same resamples for the remedy
  and the reference, `_paired_cluster_boot` in `echo/real.py`), 5000 resamples, seed
  `group_seed("b1", model, measure)`.
- A negative cost (the remedy improves the forecast) is a possible result and is reported as such.

## 5. Predictions (written before the run; no verdict thresholds)
1. `nan_mask` costs little for the models that take NaN natively (Bolt small / base, Chronos-2, TiRex, T5).
2. `interp` costs more than `nan_mask` for the same models, because the straight line cuts the daily hump.
3. For TimesFM, `nan_mask` ≈ `interp`.

They are reported with their CIs, without a verdict.

## 6. Gate (CPU, before the TSFMs)
Exact checks, on every window (if one fails: stop):
- `seasonal_naive`: the forecast = day −1 of the repaired context (`nan_mask`: hours 05–16 taken from
  day −2); MAE equal to the value computed directly in numpy, tolerance 1e-9.
- `seasonal_median`: the forecast = per-hour median of the 8 days of the repaired context (`nan_mask`:
  the median of the 7 left at hours 05–16); same tolerance.
- For both baselines, the forecast outside hours 05–16 does not change (exact), so their cost outside
  05–16 is exactly 0.
- MAE untreated = `mae_clean` of `results/real/real_A/` window by window, tolerance 1e-6 (same windows,
  same call); checked for the TSFMs too, after their run.

Expected results (reported as matching / not matching; if one does not match: report and wait before the GPU):
- The 8-day median is almost unaffected by one repaired day (one day changes at most one of the 8 values
  per hour, so the median moves at most to the neighbouring order statistic):
  |cost seasonal_median| < |cost seasonal_naive| for every remedy.
- `seasonal_naive` with `interp`: cost > 0 (lower CI > 0), because the line cuts the daily hump and naive
  copies day −1 straight into the forecast.

## 7. Outputs (branch only)
- `results/real/b1_false_alarm/` (per-window rows, one CSV per model + `baselines.csv`),
  `results/real/b1_gate.csv`;
- `results/real/b1_false_alarm_cost.csv`: per model × remedy, the costs (24 h, 05–16, other hours) and the
  width change, each with its CI, the mean MAEs, n windows, n clusters;
- `figures/real/b1_false_alarm_cost.png`.

Run: `python scripts/b1_false_alarm.py` (baselines = gate, CPU), `--tsfm KEYS` (from `.venv-moirai`:
`--tsfm moirai`, raw rows only), `--report` (summary + figure from all the rows).
