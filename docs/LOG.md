# Log

The step-by-step log of the project (question → what was run → what came out). The
earlier entries are still in README.md and move here in step 3 of the reorganization.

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
