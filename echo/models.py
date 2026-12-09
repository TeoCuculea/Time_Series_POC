"""TSFM wrappers: all return forecast(batch_ctx, h) -> (batch, horizon, 3); MODELS = the model registry."""

import math
from dataclasses import dataclass
from typing import Callable, Protocol, runtime_checkable

import numpy as np


@runtime_checkable
class Forecaster(Protocol):
    """The interface every model follows (TSFM wrappers and baselines).

    batch_ctx: (n_series, context_len) contexts; h: forecast horizon.
    Returns (n_series, h, 3) = quantiles [q0.1, median, q0.9] for TSFMs, or
    (n_series, h) for baselines without an interval (split_q handles both).
    Like an abstract class in C++, but any function with this signature fits:
    no inheritance needed."""

    def __call__(self, batch_ctx: np.ndarray, h: int) -> np.ndarray: ...


def check_context(n_steps, limit, model_name):
    """Stop if the context is longer than the model accepts: most wrappers would
    otherwise keep only the last `limit` steps without any warning."""
    assert n_steps <= limit, (f"{model_name}: context of {n_steps} steps is longer than "
                              f"the model limit ({limit}) and would be cut silently")


def make_chronos(model_id="amazon/chronos-bolt-small", device="cuda", dtype="float32") -> Forecaster:
    """Return a function forecast(batch_ctx, h) -> quantiles (batch, horizon, 3).

    Last axis = quantiles [0.1, 0.5, 0.9]; split_q() separates them.

    Tested with chronos-forecasting 2.3.2 + transformers 5.23:
      - predict_quantiles takes the series as `inputs=` (not `context=`);
      - dtype is passed as `dtype=` (transformers 5 renamed `torch_dtype`).
    float32 by default: the metric is a DIFFERENCE between two nearly
    identical forecasts, and bfloat16 rounding would add spurious noise to `control`.
    """
    import torch
    from chronos import BaseChronosPipeline, Chronos2Pipeline

    # from_pretrained reads the model config and picks the right class
    # on its own: ChronosBoltPipeline or Chronos2Pipeline
    pipe = BaseChronosPipeline.from_pretrained(
        model_id, device_map=device, dtype=getattr(torch, dtype)
    )
    q = [0.1, 0.5, 0.9]
    limit = pipe.model_context_length       # Bolt: 2048 steps; Chronos-2: from its config

    def forecast_bolt(batch_ctx, h):
        check_context(np.shape(batch_ctx)[-1], limit, model_id)
        # 2D tensor (batch, time); the pipeline moves it to the GPU itself
        ctx = torch.tensor(np.asarray(batch_ctx), dtype=torch.float32)
        quantiles, mean = pipe.predict_quantiles(
            inputs=ctx, prediction_length=h, quantile_levels=q
        )
        # quantiles: (batch, horizon, 3) in fp32 on CPU: q0.1, median, q0.9
        return quantiles.numpy()

    def forecast_chronos2(batch_ctx, h):
        check_context(np.shape(batch_ctx)[-1], limit, model_id)
        # Chronos-2 wants 3D: (batch, variables, time); we have a single variable
        ctx = torch.tensor(np.asarray(batch_ctx), dtype=torch.float32)[:, None, :]
        quantiles, mean = pipe.predict_quantiles(
            inputs=ctx, prediction_length=h, quantile_levels=q,
            cross_learning=False,  # series in the batch do NOT share information
        )
        # list with one tensor (1, horizon, 3) per series -> (batch, horizon, 3)
        return np.stack([qt[0].float().cpu().numpy() for qt in quantiles])

    return forecast_chronos2 if isinstance(pipe, Chronos2Pipeline) else forecast_bolt


def make_chronos_t5(model_id="amazon/chronos-t5-small", device="cuda", num_samples=20,
                    seed=0, max_seqs=600) -> Forecaster:
    """Original Chronos (T5): values quantized into tokens, forecast by SAMPLING.

    Unlike Bolt, each call draws num_samples random trajectories; the median
    and quantiles come from these samples. To make the result reproducible,
    we reset the seed on EVERY call: the clean and the anomalous twin thus get
    the same random sequence, and part of the sampling noise cancels out in
    the difference.
    Output: (batch, horizon, 3) = q0.1, median, q0.9, as in make_chronos.
    max_seqs = series × samples generated at once (see below)."""
    import torch
    from chronos import BaseChronosPipeline
    pipe = BaseChronosPipeline.from_pretrained(model_id, device_map=device, dtype=torch.float32)
    limit = pipe.model_context_length       # 512 steps for the T5 models

    def forecast(batch_ctx, h, seed=seed, num_samples=num_samples):
        check_context(np.shape(batch_ctx)[-1], limit, model_id)
        # series × samples generated at once: T5 copies the encoded context for
        # every sample. 1500 filled the 16 GB GPU on 100-series batches and Windows
        # spilled into system RAM (a 5-minute grid ran > 55 min); 600 stays in VRAM.
        # The seed is reset once per call, so clean and anomalous batches of the same
        # size still get the same random draws series by series.
        chunk = max(1, max_seqs // num_samples)
        torch.manual_seed(seed)
        ctx = torch.tensor(np.asarray(batch_ctx), dtype=torch.float32)
        outs = []
        for i in range(0, len(ctx), chunk):
            q, _ = pipe.predict_quantiles(inputs=ctx[i:i + chunk], prediction_length=h,
                                          quantile_levels=[0.1, 0.5, 0.9],
                                          num_samples=num_samples)
            outs.append(q.numpy())
        return np.concatenate(outs)

    def samples(batch_ctx, h, seed=seed, num_samples=num_samples):
        """The raw sampled trajectories (batch, num_samples, h): same seed and chunks as
        forecast, so their median / quantiles are exactly those of forecast."""
        check_context(np.shape(batch_ctx)[-1], limit, model_id)
        chunk = max(1, max_seqs // num_samples)
        torch.manual_seed(seed)
        ctx = torch.tensor(np.asarray(batch_ctx), dtype=torch.float32)
        outs = [pipe.predict(ctx[i:i + chunk], prediction_length=h, num_samples=num_samples).numpy()
                for i in range(0, len(ctx), chunk)]
        return np.concatenate(outs)

    forecast.samples = samples          # exploratory use only (echo/explore_t5.py)
    forecast.sampling = True            # forecasts by sampling: twins go in separate calls of the same size
    return forecast


def make_moirai(model_id="Salesforce/moirai-2.0-R-small", device="cuda",
                batch_size=256) -> Forecaster:
    """Moirai 2.0 (Salesforce), output (batch, horizon, 3) like the other models.

    WARNING: runs only in .venv-moirai (uni2ts requires numpy 1.26 / torch<2.5,
    incompatible with the main environment; see docs/MODELS.md). The weights are
    under CC BY-NC 4.0. NaN values are filled by uni2ts with the causal mean,
    and the model also receives the mask of observed values."""
    from uni2ts.model.moirai2 import Moirai2Forecast, Moirai2Module
    module = Moirai2Module.from_pretrained(model_id)
    model = Moirai2Forecast(module=module, prediction_length=1, context_length=1,
                            target_dim=1, feat_dynamic_real_dim=0,
                            past_feat_dynamic_real_dim=0).to(device).eval()
    levels = [round(float(x), 3) for x in module.quantile_levels]
    idx = [levels.index(0.1), levels.index(0.5), levels.index(0.9)]

    def forecast(batch_ctx, h):
        batch_ctx = np.asarray(batch_ctx, dtype=np.float32)
        # no hard cut here (context_length is set to the input length), but the model
        # was trained on at most max_seq_len patches: beyond that it extrapolates
        n_patches = math.ceil(batch_ctx.shape[1] / module.patch_size)
        check_context(n_patches, module.max_seq_len, f"{model_id} (in patches)")
        outs = []
        with model.hparams_context(prediction_length=h, context_length=batch_ctx.shape[1]):
            for i in range(0, len(batch_ctx), batch_size):
                p = model.predict(past_target=[c for c in batch_ctx[i:i + batch_size]])
                outs.append(np.asarray(p).reshape(len(p), len(levels), h))   # (batch, quantiles, h)
        q = np.concatenate(outs)[:, idx, :]                                  # (batch, 3, h)
        return np.transpose(q, (0, 2, 1))                                    # (batch, h, 3)

    return forecast


def make_timesfm(model_id="google/timesfm-2.5-200m-pytorch", max_context=512,
                 max_horizon=128) -> Forecaster:
    """TimesFM 2.5 (Google), with the same output as make_chronos: (batch, horizon, 3).

    Tested with timesfm 3.0.2. The compile() settings are the ones recommended
    in the README. torch_compile=False: torch.compile needs Triton, which is
    missing on Windows (without it the model just runs a bit slower).
    TimesFM returns 10 columns: 0 = mean, 1..9 = quantiles 0.1..0.9."""
    import timesfm
    model = timesfm.TimesFM_2p5_200M_torch.from_pretrained(model_id, torch_compile=False)
    model.compile(timesfm.ForecastConfig(
        max_context=max_context,       # our context: at most 8 × 48 = 384 steps
        max_horizon=max_horizon,       # rounded to a multiple of 128 by the library
        normalize_inputs=True,
        use_continuous_quantile_head=True,
        force_flip_invariance=True,
        infer_is_positive=True,        # irrelevant: our series also have negative values
        fix_quantile_crossing=True,
        per_core_batch_size=64,
    ))

    def forecast(batch_ctx, h):
        # the compiled max_context (may be rounded up to a whole patch); longer inputs are cut
        check_context(np.shape(batch_ctx)[-1], model.forecast_config.max_context, model_id)
        _, q = model.forecast(horizon=h, inputs=[np.asarray(c, dtype=np.float32) for c in batch_ctx])
        return np.asarray(q)[:, :h][..., [1, 5, 9]]     # q0.1, median, q0.9

    return forecast


def make_tirex(model_id="NX-AI/TiRex", device="cuda") -> Forecaster:
    """TiRex (NX-AI, xLSTM architecture, not a transformer), output (batch, horizon, 3).

    Tested with tirex-ts 1.4.2. backend="torch": the dedicated CUDA kernels
    need the xlstm package, which is hard to build on Windows; the torch
    variant gives the same results, only slower."""
    import torch
    from tirex import load_model
    model = load_model(model_id, device=device, backend="torch")
    levels = list(model.config.quantiles)
    idx = [levels.index(0.1), levels.index(0.5), levels.index(0.9)]

    def forecast(batch_ctx, h):
        check_context(np.shape(batch_ctx)[-1], model.max_context_length, model_id)   # 2016 by default
        ctx = torch.tensor(np.asarray(batch_ctx), dtype=torch.float32)
        q, _ = model.forecast(context=ctx, prediction_length=h, output_type="numpy")
        return np.asarray(q)[..., idx]

    return forecast


# ---------------------------------------------------------------- the model registry
# The only place that describes the 7 TSFMs; the CLI, figures, H4, the real-data pilot, make_doc.py and
# check_doc_numbers.py read from it (tests/test_models_registry.py: it reproduces the old dicts).

@dataclass(frozen=True)
class ModelSpec:
    """One TSFM.

    key: short CLI name (--tsfm KEY); name: model name in the CSVs; label: display name (figures,
    docx tables); short: short name in the docx text; nan: how the model sees the NaN of nan_mask,
    3 values: native / causal_mean_fill / linear_interp (docs/H4_design.md, section 5);
    venv: environment it runs in, 2 values: .venv / .venv-moirai; nan_rule: in the H4 / experiment B
    rule (native NaN); color, marker: figure style; chronos_id: Hugging Face ID when loaded with
    make_chronos (--chronos KEY), else None; loader: function that loads the model."""
    key: str
    name: str
    label: str
    short: str
    nan: str
    venv: str
    nan_rule: bool
    color: str
    marker: str
    chronos_id: str | None
    loader: Callable[[], Forecaster]


# 7 TSFMs, in the order of the tables and figures; colours: slots of the validated palette, plus
# different markers, so that identity does not depend on colour alone
MODELS = (
    ModelSpec("small", "chronos_bolt_small", "Chronos-Bolt small", "Bolt small", "native", ".venv", True,
              "#2a78d6", "o", "amazon/chronos-bolt-small", lambda: make_chronos("amazon/chronos-bolt-small")),
    ModelSpec("base", "chronos_bolt_base", "Chronos-Bolt base", "Bolt base", "native", ".venv", True,
              "#eb6834", "s", "amazon/chronos-bolt-base", lambda: make_chronos("amazon/chronos-bolt-base")),
    ModelSpec("c2", "chronos_2", "Chronos-2", "Chronos-2", "native", ".venv", True,
              "#1baf7a", "^", "amazon/chronos-2", lambda: make_chronos("amazon/chronos-2")),
    ModelSpec("timesfm", "timesfm_2p5", "TimesFM 2.5", "TimesFM", "linear_interp", ".venv", False,
              "#eda100", "v", None, lambda: make_timesfm()),
    ModelSpec("tirex", "tirex", "TiRex", "TiRex", "native", ".venv", True,
              "#e87ba4", "P", None, lambda: make_tirex()),
    ModelSpec("t5", "chronos_t5_small", "Chronos T5 small", "T5", "native", ".venv", True,
              "#008300", "X", None, lambda: make_chronos_t5()),
    ModelSpec("moirai", "moirai_2_small", "Moirai 2.0 small", "Moirai", "causal_mean_fill", ".venv-moirai", False,
              "#6250d6", "*", None, lambda: make_moirai()),
)
BY_KEY = {m.key: m for m in MODELS}                  # --tsfm key -> ModelSpec
BY_NAME = {m.name: m for m in MODELS}                # CSV name -> ModelSpec
LABEL = {m.name: m.label for m in MODELS}            # CSV name -> display name
SHORT = {m.name: m.short for m in MODELS}            # CSV name -> short name in the docx text
NAN_RULE = tuple(m.name for m in MODELS if m.nan_rule)   # the 5 native-NaN models (H4 / experiment B rule)
DEFAULT_KEYS = ("small", "base", "c2", "timesfm", "tirex")   # --tsfm alone: the 5 base models

# The 5 baselines, in the order of the runs (their rows go to baselines.csv, echo/paths.py)
BASELINE_NAMES = ("seasonal_naive", "seasonal_mean", "seasonal_median", "context_parrot", "parrot_fullP")


def summary_groups():
    """Groups of models with a summary file / figure of their own: (suffix, model names). The 5 base models
    (DEFAULT_KEYS) -> no suffix (h3_summary.csv, persist_dh.png); every other model of the registry alone ->
    _<key> (h3_summary_t5.csv, persist_dh_moirai.png). Reads MODELS when called."""
    base = tuple(m.name for m in MODELS if m.key in DEFAULT_KEYS)
    return [("", base)] + [(f"_{m.key}", (m.name,)) for m in MODELS if m.key not in DEFAULT_KEYS]


# How the baselines see the NaN of nan_mask, 2 values: seasonal_fill (NaN filled from the previous
# period) / nan_aware (nanmean, nanmedian)
BASELINE_NAN = {"seasonal_naive": "seasonal_fill", "context_parrot": "seasonal_fill",
                "parrot_fullP": "seasonal_fill", "seasonal_mean": "nan_aware", "seasonal_median": "nan_aware"}
# Model name (TSFM or baseline) -> how it sees the NaN of nan_mask
NAN_HANDLING = {**{m.name: m.nan for m in MODELS}, **BASELINE_NAN}

# Chronos models of --chronos: short name -> (name in the CSVs, Hugging Face ID)
CHRONOS_MODELS = {m.key: (m.name, m.chronos_id) for m in MODELS if m.chronos_id}
# All TSFMs: short name -> (name in the CSVs, function that loads the model); moirai only from .venv-moirai
TSFM_MODELS = {m.key: (m.name, m.loader) for m in MODELS}
