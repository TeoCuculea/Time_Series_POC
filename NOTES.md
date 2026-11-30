# Lab notes: models, versions, licences

## Models used

| Model | Hugging Face ID | Package (version) | Licence |
|---|---|---|---|
| Chronos-Bolt small | `amazon/chronos-bolt-small` | chronos-forecasting 2.3.2 | Apache-2.0 |
| Chronos-Bolt base | `amazon/chronos-bolt-base` | chronos-forecasting 2.3.2 | Apache-2.0 |
| Chronos-2 | `amazon/chronos-2` | chronos-forecasting 2.3.2 | Apache-2.0 |
| TimesFM 2.5 (200M) | `google/timesfm-2.5-200m-pytorch` | timesfm 3.0.2 | Apache-2.0 |
| TiRex | `NX-AI/TiRex` | tirex-ts 1.4.2 | **NXAI Community License** |
| Chronos T5 small | `amazon/chronos-t5-small` | chronos-forecasting 2.3.2 | Apache-2.0 (model card) |
| Moirai 2.0 small | `Salesforce/moirai-2.0-R-small` | uni2ts 2.0.0 (code Apache-2.0) | **CC BY-NC 4.0** (weights, model card) |

The Apache-2.0 licences are the ones declared by the packages / model cards;
to be checked once more on the model card before the final citation.

## Moirai 2.0: licence and separate environment

- The weights are under **CC BY-NC 4.0**: non-commercial use allowed (a thesis
  is fine), with attribution. The uni2ts code is Apache-2.0.
- uni2ts 2.0.0 requires `numpy~=1.26`, `scipy~=1.11`, `torch<2.5`: no packages
  for Python 3.13, and torch < 2.5 does not support the Blackwell GPU (sm_120).
  Solution: a separate venv `.venv-moirai` (Python 3.13, torch 2.11+cu128),
  uni2ts installed with `--no-deps`, dependencies in recent versions.
  **This is not the combination tested by the authors**: the Moirai results
  must be checked (forecast error at noise level, ordered quantiles) before
  the grid.
- Run: `.venv-moirai\Scripts\python.exe echo_poc.py --grid2 --tsfm moirai ...`
  (it also needs pandas / matplotlib in that venv).

## Chronos T5: sampling

- The forecast comes from `num_samples` random trajectories; the seed is reset
  on every call, so the clean and the anomalous twin get the same random
  sequence (the noise partly cancels out in the difference).
- 20 samples (default): the mean echo varies by ±0.002 across seeds;
  on a single series, the spread across seeds is ~0.03.
- Memory: series × samples generated at once ≤ 1500 (otherwise OOM on 16 GB).

## TiRex: NXAI Community License

TiRex is **not** under a standard open-source licence. The licence (NXAI
Community License Agreement, 27 May 2025, NXAI GmbH, Linz) is derived from the
Meta Llama 3 Community License. In short:

- use, including for research, is allowed free of charge (§1.a);
- if you **redistribute** the NXAI materials (code, weights) or a product that
  uses them: a copy of the licence + the notice "Built with technology from NXAI"
  + a Notice file with the attribution text (§1.b);
- a separate commercial licence is needed only for companies with annual
  revenue above €100M that integrate TiRex into a commercial product (§2).

This repo does **not** redistribute TiRex code or weights: the package is
installed with pip, and the weights are downloaded from Hugging Face. In the
thesis: cite the model and mention the licence (NXAI Community License), not
just "open-source".
Full text: `.venv/Lib/site-packages/tirex_ts-1.4.2.dist-info/licenses/LICENSE`.

## Run settings that may matter

- All models in float32 (the metric is a difference between nearly identical forecasts).
- Chronos-2: `cross_learning=False`, so that the series in a batch do not share information.
- TimesFM: `torch_compile=False` (Triton is missing on Windows); `ForecastConfig`
  with the settings recommended in the README (normalize_inputs, continuous
  quantile head, flip invariance, fix_quantile_crossing). TimesFM internally
  replaces NaN values by linear interpolation.
- TiRex: `torch` backend (the dedicated CUDA kernels need the `xlstm` package).
- Bolt, Chronos-2, TimesFM, TiRex are deterministic at inference: reruns give
  exactly the same numbers (verified for Chronos, difference 0).

## Tags

- `grid2-2026-11-22`: the proportional grid, Chronos models only.
- `grid2-5models-2026-11-22`: the proportional grid with all 5 TSFMs,
  the persistence / patch tests and the absolute interval width.
