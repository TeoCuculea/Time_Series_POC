# Real-data pilot design: German grid load (SMARD 410), pre-registered

**Status:** fixed on 4 Dec 2026, before any model run on real data (TSFM or baseline).
Everything below is decided now; later changes go into dated amendments at the end, as
in docs/H4_design.md.

**Question:** does the echo measured on synthetic series replicate on real hourly load?
Two experiments:
- **A**: one-off burst; does each model's echo class (above / below 0.3) carry over?
- **B** (run later): short H4; does nan_mask keep a recurrent pattern on real data?

## 1. Data

- **Source:** Bundesnetzagentur | SMARD.de, series 410 (grid load, MWh, hourly), CC BY 4.0;
  details in data/real/README.md. Rebuilt with `python scripts/fetch_smard.py`.
- **Regions (5):**
  - DE;
  - the 4 transmission zones 50Hertz, Amprion, TenneT and TransnetBW.

  DE-LU is left out: it contains Luxembourg.
- **Range used:** 2026-01-01 00:00 to 2026-12-03 23:00. That gives 8,088 hours per region,
  with no missing value.
- **Revisions:** the last ~2 weeks are near real time and may be revised, so **the last
  forecast day is 27 Nov 2026**. Later hours enter only the extreme-value medians (rule
  in section 3).
- **Time zone: everything is in Europe/Berlin local time:**
  - the windows and the 00:00 origin;
  - the period P = 24 (one local day);
  - the anomaly hours 05–16.

  DST days are excluded (section 3), so every window is 216 consecutive hours with the
  same UTC offset, and hour h of every day is local hour h.

## 2. Windows

- **Length:** 192 h context (8 days) + 24 h forecast (1 day), P = 24.
- **Origin:** Thursday or Friday at 00:00, local time. The forecast day is that Thursday or
  Friday.
- **Where k = 1 and k = 2 fall:**

  | origin | k = 1 | k = 2 |
  |---|---|---|
  | Thursday | Wednesday | Tuesday |
  | Friday | Thursday | Wednesday |

  So the anomaly and the echo window always fall on working days. The context still holds
  one weekend.
- **Candidates:** all Thursday / Friday origins with a full 192 h context inside the range
  and a forecast day up to 27 Nov. That is 93 per region, 465 in total.

## 3. Exclusions

A window (context + forecast day, 9 local days) is excluded if any of the following holds:
- it contains **a public holiday** of the region. A holiday counts for the region if it is
  national or holds in at least one Land the zone touches (a conservative rule). Explicit
  table for 2026:
  - national: 1 Jan, 3 Apr, 6 Apr, 1 May, 14 May, 25 May, 3 Oct, 25 Dec, 26 Dec;
  - regional:

    | date | Länder |
    |---|---|
    | 6 Jan | BW, BY, ST |
    | 8 Mar | BE, MV |
    | 4 Jun | BW, BY, HE, NW, RP, SL, SN, TH |
    | 15 Aug | SL, BY |
    | 20 Sep | TH |
    | 31 Oct | BB, HB, HH, MV, NI, SN, ST, SH, TH |
    | 1 Nov | BW, BY, NW, RP, SL |
    | 18 Nov | SN |
  - region → Länder:

    | region | Länder |
    |---|---|
    | DE | all 16 |
    | 50Hertz | BE, BB, HH, MV, SN, ST, TH |
    | Amprion | NW, RP, SL, HE, BY, BW, NI |
    | TenneT | SH, NI, HB, HE, BY |
    | TransnetBW | BW |
- it contains **a DST day:** 29 Mar (23 h) or 25 Oct (25 h). These days break P = 24.
- it contains **a missing value**.
- it contains **an extreme hour:**
  - residual = value − median of the same hour-of-week (day of week × local hour) over
    ±4 weeks (|Δt| ≤ 28 days), with holiday days left out of the median;
  - MAD = 1.4826 · median |residual| over the region's non-holiday hours (whole range);
  - an hour is extreme if |residual| > 5 · MAD.

  The "same hour inside the window" variant flagged most windows, because weekends deviate
  from the weekday median, so it is not used.

Measured before this design (data in memory, no model):
- excluded: 125 windows for holidays, 20 for DST, 0 for missing values, 32 for extremes;
- **293 windows remain.**
- **May is empty in every region:** 1 May, 14 May, 25 May and 4 Jun leave no 9-day window
  free of holidays.
- **Amprion has no August window:** 15 Aug holds in BY and SL.

The counts are recomputed in code (step 3) and reported.

## 4. The sample of 100 windows

- **Cells:** region × month of the origin. With May empty, there are 50 cells, minus the
  other empty ones (Amprion August).
- **Rule:** 2 windows per cell, so every region keeps **20 windows**.
  - Inside a cell, the two windows come from **different ISO weeks** when possible. A
    Thursday and a Friday of the same week share 7 of their 8 context days.
  - A region whose non-empty cells cannot give 20 windows (an empty cell, or a cell with
    fewer than 2 eligible windows) gets the missing windows from random cells of the same
    region. A cell is drawn at random among those with windows left, then a window from it,
    preferring an ISO week not yet used in that cell.
- **Randomness:** one generator, `numpy.random.default_rng(0)`, used in a fixed order:
  - regions in the order DE, 50Hertz, Amprion, TenneT, TransnetBW;
  - inside each region, the months in calendar order;
  - then the deficit draws.
- **Output:** the chosen windows go to `results/real_windows.csv` (region, origin, month,
  ISO week). There are no data values in it.

## 5. Injection, scale, metric

- **Clean twin:** the real window, as it is. **Anomalous twin:** the same window plus the
  anomaly. Both are built with `make_twins` (echo/data.py).
- **Echo:** `echo_ratio` (echo/metrics.py) on the median forecast, as on synthetic data.
- **Anomaly shapes:** as in grid2 (`proportional_configs`, P = 24).

  | anomaly | length | offset | local hours |
  |---|---|---|---|
  | burst P/2 | 12 h | 5 | 05–16 |
  | burst P | 24 h | 0 | 00–23 |
- **σ, the unit of the amplitude:**
  - **main:** std of the 192 h context (sd_method "std", as on synthetic data);
  - **robustness:** sd_method "mad" (1.4826 · MAD of the seasonal differences, P = 24),
    reported side by side and **not used in the verdict**.

## 6. Confidence intervals

- **Cluster bootstrap by ISO week of the origin.** The regions are not independent: DE is
  roughly the sum of the 4 zones, and they share weather and calendar. All windows whose
  origin falls in the same ISO week form one cluster, whatever their region.
- **Procedure:** resample whole clusters with replacement, then take the mean over all
  windows of the drawn clusters.
  - 5,000 resamples, 95% percentile CI;
  - seed = `group_seed` of the group key, as everywhere else.
- **The number of clusters in the sample is reported next to every CI.**
- **Group differences** (section 7) are computed on the same resample for every model, so
  they are paired.

## 7. Experiment A: one-off burst

- **Grid:** burst P/2 and burst P × amplitude 3σ, 5σ × k = 1, 2, giving 8 cells. They are
  run with both σ methods, std (main) and mad (robustness).
- **Models (12):**
  - 7 TSFMs: Chronos-Bolt small, Chronos-Bolt base, Chronos-2, Chronos T5 small,
    TimesFM 2.5, TiRex, Moirai 2.0 small;
  - 5 baselines: seasonal naive, seasonal mean, seasonal median, context parroting and
    its full-period variant.
- **Reported, not in the verdict:**
  - each model's MAE of the clean forecast on the real forecast day, next to the
    seasonal-naive MAE (does the model forecast this series reasonably?);
  - all 8 cells, the control (outside the window) and the mad results.

### Verdict for A (decided now)

- **Cell:** burst P/2, 5σ, k = 1, σ = std.
- **Real class of a model, by its real CI against 0.3:**
  - above: CI low > 0.3;
  - below: CI high < 0.3;
  - undecided otherwise.
- **Synthetic reference:** results/grid2.csv, P = 24, same cell, 100 series, bootstrap CI.

  | model | synthetic echo [95% CI] | synthetic class |
  |---|---|---|
  | Chronos-Bolt base | 0.520 [0.464; 0.576] | above |
  | Moirai 2.0 small | 0.436 [0.404; 0.470] | above |
  | Chronos-2 | 0.437 [0.340; 0.543] | above |
  | TimesFM 2.5 | 0.110 [0.098; 0.122] | below |
  | TiRex | 0.020 [0.014; 0.027] | below |
  | Chronos-Bolt small | 0.297 [0.263; 0.332] | undecided (at the threshold) |
- **The 5 models with a decided class (above or below):**
  - A model *contradicts* if its real CI lies entirely on the other side of 0.3 from its
    synthetic class. For an "above" model that means CI high < 0.3; for a "below" model,
    CI low > 0.3.
  - It *replicates* if its real mean is on the same side of 0.3 as its synthetic class
    and it does not contradict.
- **Chronos-Bolt small (synthetic class undecided):**
  - it *replicates* if its real CI is not entirely below 0.3;
  - it *contradicts* if its real CI is entirely below 0.3.
- **A replicates if no model contradicts and at least 5 of the 6 replicate.**
- **Secondary result, also pre-registered:**
  - D = mean echo of the high group − mean echo of the low group;
  - high group: Bolt small, Bolt base, Moirai, Chronos-2; low group: TiRex, TimesFM;
  - each group mean = the unweighted mean of its models' mean echoes;
  - D is computed on the same cluster resamples for every model, and it holds if its CI
    excludes 0 (CI low > 0).
- **Chronos T5 is reported, not in the rule.** It samples, and on synthetic data its echo
  depended on the distance from the origin (exploratory).

## 8. Experiment B: short H4 (step 5, run later)

- **Same 100 windows.** Burst P/2 at 5σ (σ = std of the clean context), offset 5 (hours
  05–16).
- **Occurrences:** m = 1 (one-off, the last context day) and m = 8 (every day of the
  context, same hours). The occurrences are built with `make_twins_repeated`.
- **Remedies, on the most recent occurrence only:** untreated, nan_mask, interp (linear).
- **Definitions as in docs/H4_design.md, section 5:**
  - E_m = mean echo;
  - K applies if E8(untreated) ≥ 0.5;
  - the K ratio = E8(remedy) / E8(untreated), with a paired bootstrap, here clustered by
    ISO week.
- **Verdict for B:** take each native-NaN model (Bolt small, Bolt base, Chronos-2, TiRex,
  T5) for which E8(untreated) ≥ 0.5. Check two conditions:
  - (i) the lower CI bound of the K ratio with nan_mask is ≥ 0.8;
  - (ii) ratio(nan_mask) − ratio(interp) > 0, with a paired cluster bootstrap and lower CI
    bound > 0.

  **B replicates if (i) and (ii) both hold for at least 4 of the 5 models.** A model with
  E8(untreated) < 0.5 is "n/a" and does not count towards the 4.
- Moirai and TimesFM (nan_mask is not native NaN for them) are reported, not in the rule.

## 9. Gates (baselines only, on CPU, before any TSFM)

The gate checks the code on real windows. Only the linear baselines have exact expected
values on any data, so only they enter the gate.

### Gate for A (step 3)

| baseline | k = 1 | k = 2 |
|---|---|---|
| seasonal_naive | 1 | 0 |
| seasonal_mean | 1/8 | 1/8 |

- The values hold per window, for every cell (2 shapes × 2 amplitudes × 2 k) and both σ
  methods.
- Tolerance 0.02 on every window.
- The median and parroting rows are reported, not gated.

### Gate for B (step 5)

- **untreated:** naive = 1 at m = 1 and m = 8; mean = m/8. Tolerance 0.02, on every window.
- **nan_mask:** the expected value is **computed per window from that window's data**, with
  tolerance 1e-6. The formulas below use these terms:
  - y = clean context;
  - s = start of the most recent occurrence;
  - the bracket = mean over the L hours of the occurrence;
  - x̄8 = per-hour mean over the 8 days;
  - x̄7 = the same without the masked day;
  - inj = the injected deviation.

  | baseline | m = 1 | m = 8 |
  |---|---|---|
  | seasonal_naive (NaN filled from the previous day) | [y(s − P) − y(s)] / inj | 1 + [y(s − P) − y(s)] / inj |
  | seasonal_mean (nanmean over 7 days) | [x̄7 − x̄8] / inj | 1 + [x̄7 − x̄8] / inj |
- **The mean deviation of the nan_mask rows from 0 / 1 is reported separately,** not in the
  gate.
- **The median and parroting rows are reported, not gated.** The Amendment-1 values of H4
  were computed for synthetic N(0; 0.1) noise and do not apply to real data.
- **Why the nan_mask rows are not 0 / 1.** On synthetic data, two consecutive periods differ
  only by noise of sd 0.1, so naive and mean with a mask give ≈ 0 (m = 1) and ≈ 1 (m = 8).
  On real load the days differ:
  - naive with a mask copies the day before yesterday instead of yesterday;
  - mean with a mask drops a working day out of 8, so the weekend weighs more.

  Measured on the 465 candidate windows (no model): the naive deviation is +0.007 on
  average, but |deviation| has median 0.069 and max 0.72; the mean deviation is −0.024 on
  average (systematic), with 65% of windows beyond 0.02. With 0 / 1 and tolerance 0.02,
  correct code would fail the gate.

  **This corrects the first version of change 1. The correction was made on 4 Dec 2026,
  before any run.**

## 10. Outputs

- **Step 3:**
  - `results/real_windows.csv`;
  - the gate for A: `results/real_A_gate.csv`, with baselines only (CPU).
- **Step 4, after the gate is checked:**
  - `results/real_A.csv` (one row per window), plus `results/real_A_moirai.csv` from
    .venv-moirai;
  - the summary with cluster CIs and the number of clusters;
  - the verdict.
- **Docx:** the pilot section of the POC docx is generated from these CSVs (docs/make_doc.py)
  and checked by scripts/check_doc_numbers.py, like the rest of the document.

## Amendment 1 (before any TSFM run on real data) — 4 Dec 2026

**1. Amprion has no August window because of extreme hours, not because of 15 Aug.**
Section 3 gave the wrong reason. 15 Aug 2026 is a Saturday, and as a holiday it removes only
the 2 windows whose 9 days contain it (origins 20 and 21 Aug). All 8 Amprion August candidates
are excluded by the extreme-hour rule: Amprion has extreme hours on 5–7 Aug and 19–21 Aug, and
every August window contains at least one of them. The rules do not change.

**2. 296 eligible windows, not 293.** The 293 of section 3 was measured during exploration on
data ending 2026-12-03 14:00. The design fixes the range to 2026-12-03 23:00. The 9 later hours
enter the region-wide MAD of the extreme-hour rule and move TransnetBW's threshold slightly.
Three TransnetBW windows that were just above it are now just below it and become eligible:
origins 5 Mar, 6 Mar and 26 Nov. With the data cut at 14:00, the code reproduces 293 exactly.

Counts in the code (`--realA`):
- 465 candidates;
- excluded: 125 for holidays, 20 for DST, 0 for missing values, and 29 more only for
  extremes;
- 296 eligible.

The sample of 100 (`results/real_windows.csv`, seed 0) is drawn from these 296.

**3. The verdict rule for B, made precise.** Section 8 said "(i) and (ii) both hold for at
least 4 of the 5 models", which leaves open what happens when some models are n/a. It is
replaced by:
- **applicable models:** the native-NaN models (Bolt small, Bolt base, Chronos-2, TiRex, T5)
  with E8(untreated) ≥ 0.5;
- **B replicates** if (i) and (ii) hold for every applicable model, with at most one failing;
- **B does not replicate** if two or more applicable models fail;
- **B is inconclusive** if fewer than 3 models are applicable.

Conditions (i) and (ii) themselves do not change.

## Note — 6 Dec 2026 (organization only; does not change the design)

- The files `results/real_*.csv` named above (`real_windows.csv`, `real_A*.csv`) were moved
  to `results/real/` (with `git mv`, so their history is kept). Their content is unchanged.
  Later outputs of the pilot (including experiment B, `real_B*`) go there too. The text
  above is the pre-registered version and still gives the old paths.
- `results/real/real_A_verdict_mad.csv` and `results/real/real_A_group.csv` were added after
  the run of experiment A, as a robustness analysis:
  - the first applies the rule of section 7 to the σ = mad rows;
  - the second gives the group difference D for each σ method.

  They are not part of the decision rule. The verdict for A is still the one on σ = std
  (`real_A_verdict.csv`), as pre-registered.

## Amendment 2 (after gate B on the baselines, before any TSFM run for B) — 6 Dec 2026

Written after `--realB` was run with the baselines only (gate B: 13 of 13 pass, commit
5113eb9) and before any TSFM run for experiment B. It adds an exploratory arm and fixes how
condition (ii) is read. The verdict rule for B (section 8 and Amendment 1, item 3) does not
change.

**1. Exploratory arm, no role in the verdict.**
- Same 100 windows and the same burst (P/2, 5σ with σ = std of the clean context, hours
  05–16). As in section 8, the remedy touches only the most recent occurrence.
- Added cells:
  - untreated at m = 2 (the burst on days −1 and −2);
  - nan_mask at m = 2 (day −1 masked, day −2 still carries the burst);
  - seasonal_med3 at m = 1 and m = 2: each hour of the masked occurrence is replaced by the
    median of the same hour on days −2, −3, −4 of the anomalous context.
- Cost: 4 more batches per model (11 instead of 7).
- Reported: E1 and E2 with cluster-bootstrap CIs (ISO weeks, section 6); E1 with
  seasonal_med3 also split by origin day (Thursday / Friday). No threshold, no decision rule.

**2. Predictions, written before the run.** Synthetic reference: H4, `results/h4_summary.csv`.
- untreated, m = 2: a large echo, as on synthetic data (E2 = 0.47–1.05 over the 7 TSFMs
  and both P).
- nan_mask, m = 2: close to 0, as on synthetic data (E2 = 0.01–0.33 over the native-NaN
  models and both P, the largest for T5 at P = 24).
- seasonal_med3, m = 2: close to 0 (synthetic: 0.01–0.14). Day −2 carries the burst, so at
  most hours it is the largest of the three values and the median comes from a clean day.
- seasonal_med3, m = 1: close to 0, but probably larger in absolute value than on synthetic
  data (synthetic: |E1| ≤ 0.002, max 0.0015). The real days differ, so the median of days
  −2 to −4 is not a copy of day −1. The effect is expected mainly for Thursday origins (45
  of the 100 windows): their days −2 to −4 are Tuesday, Monday and Sunday. For Friday
  origins (55) they are Monday to Wednesday.
- The exploratory comparison of nan_mask with seasonal_med3 is made at E1 and at E2.

**3. How condition (ii) is read (fixed now).**
- On real load, interp also cuts the normal daily profile, not only the anomaly: the
  straight line between hours 04 and 17 removes the daytime hump.
- With the baselines, seasonal naive gives −0.29 with interp at both m = 1 and m = 8
  (`results/real/real_B_summary.csv`, commit 5113eb9).
- Condition (ii) therefore favours nan_mask partly for this reason, and not only because
  NaN tells the model that the values are missing.
- The verdict stays exactly as pre-registered. Next to it, the comparison of nan_mask with
  seasonal_med3 at m = 1 and m = 2 (E1, E2) is reported as exploratory.

**4. Extended gate (baselines only, on CPU, before any TSFM).**
- untreated, m = 2: naive = 1, mean = 2/8 = 0.25, tolerance 0.02 on every window.
- nan_mask, m = 2, and seasonal_med3, m = 1 and m = 2: the expected value is computed per
  window from that window's data, with tolerance 1e-6. The formulas use these terms:
  - c₋ⱼ = clean day −j;
  - M = per-hour median of days −2, −3, −4 of the anomalous context;
  - x̄8 / x̄7 = per-hour mean of the clean context over the 8 days / without day −1;
  - the bracket = mean over the L hours of the occurrence;
  - inj = the injected deviation of one occurrence.

  | baseline | nan_mask, m = 2 | seasonal_med3, m = 1 | seasonal_med3, m = 2 |
  |---|---|---|---|
  | seasonal_naive (NaN filled from day −2) | 1 + [c₋₂ − c₋₁] / inj | [M − c₋₁] / inj | [M − c₋₁] / inj |
  | seasonal_mean (nanmean over 7 days) | 1/7 + [x̄7 − x̄8] / inj | [M − c₋₁] / (8 · inj) | 1/8 + [M − c₋₁] / (8 · inj) |

  At m = 1, M is the median of three clean days; at m = 2, day −2 carries the burst.
- The median and parroting rows of the arm are reported, not gated.

## Note — 6 Dec 2026 (organization only; the text above is unchanged)

The result files moved to subfolders of `results/` (`git mv`, contents unchanged; mapping in
`echo/paths.py`). The pilot files were already in `results/real/` (note above); the other paths
named in this document are now:

| path in the text above | path now |
|---|---|
| `results/real_windows.csv`, `results/real_A*.csv`, `results/real_*.csv` | `results/real/real_windows.csv`, `results/real/real_A*.csv`, `results/real/real_*.csv` (moved earlier) |
| `results/grid2.csv` (synthetic classes, section 7) | `results/grid/grid2.csv` |
| `results/h4_summary.csv` (synthetic H4 reference) | `results/h4/h4_summary.csv` |
| `results/summary2_ci.csv` (figure `real_vs_synth.png`) | `results/grid/summary2_ci.csv` |
| `docs/make_doc.py` (generator of the docx) | `scripts/make_doc.py` (moved the same day, step 2) |

## Note — 6 Dec 2026, one CSV per model (organization only; the text above is unchanged)

The per-series results are now one CSV per model in a folder (reorganization step 3b c,
`scripts/migrate_one_csv_per_model.py`; every row copied as text, none recomputed). The paths named
above are now:

| path in the text above (or in the notes above) | path now |
|---|---|
| `results/real_A.csv`, `results/real/real_A.csv` | `results/real/real_A/baselines.csv` + `results/real/real_A/<model>.csv` (one per TSFM) |
| `results/real_A_moirai.csv`, `results/real/real_A_moirai.csv` | `results/real/real_A/moirai_2_small.csv` |
| `results/real/real_B.csv`, `real_B_moirai.csv` | `results/real/real_B/baselines.csv` + `<model>.csv`, `results/real/real_B/moirai_2_small.csv` |
| `results/grid2.csv`, `results/grid/grid2.csv` (synthetic classes, section 7) | `results/grid/grid2/baselines.csv` + `<model>.csv` |

The reports (`real_A_gate.csv`, `real_A_summary.csv`, `real_A_verdict.csv`, `real_B_*.csv`, ...) stay in
`results/real/` under the same names. Moirai is now run with `real-a --tsfm moirai` / `real-b --tsfm moirai`
from .venv-moirai (`--suffix _moirai` is no longer needed: ignored, with a message); the reports read all
files of `results/real/real_A/` (or `real_B/`) in a fixed order (baselines, then the models in the order of
the registry). Gates, summaries and verdicts are identical byte for byte to those before the change.
