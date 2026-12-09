# Plausibility B: the decision rule

Experiment: plausibility B (`plaus`, `echo/plausibility.py`; docx section 5.6). The same upward burst
(P/2, offset P/5, k = 1) on 8 points of the cycle, in range / out of range, a dose–response sweep
(0.25–3 × a_in) and mirrored drops; 5 models, P = 24 and 48, 100 series. Run on 22 Nov 2026 (commit
`0d2bbcc`, tag `plausibility-2026-11-22`), after the rule below was fixed.

Until 6 Dec 2026 the rule existed only in the conversation of 22 Nov 2026; this file records it.

## 1. The rule (transcrisă pe 6 dec. 2026 din conversația din 22 nov.)

Transcribed on 6 Dec 2026, word for word, from the conversation of 22 Nov 2026, message of 18:13 UTC
(20:13 local time), before the run:

> ### Regula de decizie, fixată înainte de rulare
> Ipoteza e susținută la un model dacă sunt îndeplinite toate trei condițiile:
> 1. la pozițiile de vale și pantă, echo(in) > echo(out), cu IC care exclude 0;
> 2. shift_sigma(out) ≤ shift_sigma(in): efectul absolut nu crește, deși anomalia e mai mare;
> 3. în curba doză–răspuns, scăderea de la 0,95 la 1,25 e mai mare decât scăderea de la 0,5 la 0,75, care are cam același raport între amplitudini.
>
> Ipoteza se extinde la modelele noi doar dacă regula e îndeplinită și la cel puțin unul dintre Chronos-2, TimesFM 2.5 și TiRex.

The same message fixed the exclusion of the series with a_in < 0.5σ (reported per position).

## 2. Confirmation (22 Nov 2026, 18:20 UTC)

Confirmed before the run, with the three conditions all required: „Regula de decizie e fixată înainte
de rulare, cu trei condiții care trebuie îndeplinite toate.” The exclusion a_in < 0.5σ was accepted on
condition that the excluded series are reported. Remark on condition 3: the steps 0.5 → 0.75 and
0.95 → 1.25 do not have exactly the same ratio (1.5 vs. 1.32), which makes the test stricter, not more
permissive.

## 3. Interpretation (6 Dec)

Written on 6 Dec 2026, after the results, when the rule was first computed in code; it reads the text
above and adds no condition.

- **Unit = the model**, as the text says („susținută la un model”): the rule is met for a model if all
  three conditions hold in each of its 4 cells, P = 24 and 48 × trough (vale) and slope (pantă).
  Position labels as in `position_shift`: level of the clean shape < 1/3 trough, > 2/3 peak, slope
  between.
- The contrasts are those of `plausibility_summary` (`results/plausibility/plausibility_summary.csv`),
  on paired series, series with a_in < 0.5σ excluded, 95% bootstrap CI:
  - condition 1: `in_out_echo` = echo(in_range) − echo(out_range); **with CI**, as the text asks:
    lower CI bound > 0;
  - condition 2: `in_out_shift` = shift_sigma(in_range) − shift_sigma(out_range) ≥ 0;
  - condition 3: `kink` = [echo(0.95) − echo(1.25)] − [echo(0.5) − echo(0.75)] > 0.
- Conditions 2 and 3 name no CI; both readings are reported: **on the mean** (condition 2: mean ≥ 0;
  condition 3: mean > 0) and **with CI** (lower CI bound > 0).
- Models: the 5 of the run, `RULE_MODELS` in `echo/plausibility.py`. Models added later (Chronos T5,
  Moirai) get rows of their own and do not enter the rule.
- Extension clause: met if the rule is met for at least one of Chronos-2, TimesFM 2.5, TiRex.
- Computed by `plausibility_rule` (`echo/plausibility.py`) into `results/plausibility/plaus_rule.csv`
  (cells, models, extension clause; both readings), rebuilt by `python echo_poc.py summaries`.

Result (6 Dec 2026, same data as on 22 Nov): the rule is met by **no model** in either reading, so the
extension clause is not met either. Cells meeting all three conditions: 2 of 20 with CI (TiRex, P = 48,
slope; TimesFM 2.5, P = 24, trough); 3 of 20 on the mean (also TiRex, P = 48, trough, whose condition 3
holds on the mean only: kink 0.009 [−0.011; 0.029]).

## 4. Erratum (6 Dec)

The hand evaluation of 22 Nov 2026 (18:29 UTC) gave „regula e îndeplinită complet doar la TiRex, P=48, pe
pantă”, counting cells. It missed TimesFM 2.5, P = 24, trough, where all three conditions hold, also with
CI: `in_out_echo` > 0, `in_out_shift` 0.030 [0.017; 0.045], `kink` 0.042 [0.022; 0.061] (the means are
the same as on 22 Nov; the CIs differ in the third decimal since the bootstrap seed per group, commit
`67b0567`). The verdict at the level of the model does not change: no model meets the rule. The sentence
of the docx (5.6, „îndeplinită într-un singur caz”) was replaced on 6 Dec 2026 by one generated from
`plaus_rule.csv` and checked by `scripts/check_doc_numbers.py`.

## 5. Note (9 Dec 2026): Chronos T5 and Moirai, before their run

Written on 9 Dec 2026, before Chronos T5 small and Moirai 2.0 small were run on the plausibility test; the
sections above are unchanged.

- The same rule (section 1, read as in section 3) and the same contrasts (`plausibility_summary`: same
  exclusion of series with a_in < 0.5σ, same paired bootstrap with one seed per group) are applied,
  unchanged, to Chronos T5 small and Moirai 2.0 small.
- The pre-registered verdict stays on the 5 models of `RULE_MODELS` (and the extension clause on Chronos-2,
  TimesFM 2.5, TiRex). T5 and Moirai are reported separately, per cell and per model, in both readings
  (rows `reported_cell` / `reported_model` of `plaus_rule.csv`); they enter neither the verdict nor the
  extension clause.
- Runs: T5 from `.venv`, Moirai from `.venv-moirai` (raw CSV only; the summaries are rebuilt from `.venv`).
- T5 seed convention, as in grid2 / H3 / H4: seed 0, reset on every call; the clean contexts and the
  anomalous contexts of each variant go in separate calls of the same size (100 series), so each twin pair
  gets the same random draws. In the plausibility test this means 14 calls of 100 series per position for T5
  instead of one call of 1400 (in one call the twins would fall in different chunks of 30 series and get
  different draws). The 5 models and Moirai are called as before, one call per position.
