"""Reference models without GPU: seasonal naive / mean / median, context parroting."""

import numpy as np

from .models import Forecaster


def seasonal_naive(ctx, h, period):
    """Repeat the last period. Expected echo: 1 at k=1, 0 at k=2."""
    last = ctx[-period:]
    reps = int(np.ceil(h / period))
    return np.tile(last, reps)[:h]


def seasonal_mean(ctx, h, period):
    """Per-phase mean over all periods in the context (NaN values are skipped).
    Expected echo ≈ 1 / (number of periods in the context)."""
    n_per = len(ctx) // period
    tail = ctx[-n_per * period:].reshape(n_per, period)
    prof = tail.mean(axis=0) if not np.isnan(tail).any() else np.nanmean(tail, axis=0)
    reps = int(np.ceil(h / period))
    return np.tile(prof, reps)[:h]


def seasonal_median(ctx, h, period):
    """Robust variant: per-phase median (NaN values are skipped). Expected echo ≈ 0."""
    n_per = len(ctx) // period
    tail = ctx[-n_per * period:].reshape(n_per, period)
    prof = np.median(tail, axis=0) if not np.isnan(tail).any() else np.nanmedian(tail, axis=0)
    reps = int(np.ceil(h / period))
    return np.tile(prof, reps)[:h]


def _parrot(ctx, h, last_end, D):
    """Shared core: best match among windows ctx[end-D:end] with D <= end <= last_end,
    then copy what followed it, tiled up to h points if it is shorter."""
    L = len(ctx)
    query = ctx[L - D:]
    best_end, best_dist = None, np.inf
    for end in range(D, last_end + 1):
        dist = np.sum((ctx[end - D:end] - query) ** 2)
        if dist < best_dist:
            best_dist, best_end = dist, end
    cont = ctx[best_end:]                # everything that followed the match
    reps = int(np.ceil(h / len(cont)))
    return np.tile(cont, reps)[:h]


def context_parrot(ctx, h, D=10):
    """Context parroting, exactly as Zhang & Gilpin, Algorithm 1 (no trainable parameters).

    1. Query = the last D points of the context.
    2. Find the length-D window closest (Euclidean distance) to the query, among
       windows that end at L − D at the latest (no overlap with the query).
    3. Copy what followed that window; if it is shorter than h, repeat it (tile).

    Why it matters here: if the match falls one period back, the copy
    includes the anomaly from one period ago (echo = 1); if it falls earlier,
    it does not (echo = 0). So the per-series echo is "all or nothing".
    """
    return _parrot(ctx, h, len(ctx) - D, D)


def context_parrot_fullP(ctx, h, period, D=10):
    """Variant (not in the paper): only windows followed by at least one full period.

    The original may match a window close to the origin and then tile a tail
    shorter than a period, which repeats a fragment of the cycle instead of the
    cycle. This variant always copies a whole period, so its echo isolates
    "copying the last matching cycle". Stored as "parrot_fullP" in the CSVs."""
    return _parrot(ctx, h, len(ctx) - period, D)


def fill_nan_seasonal(ctx, period):
    """Copy of ctx where every NaN takes the value at the same phase one period earlier
    (for the baselines that cannot skip NaN: naive, parroting; our rule, not the paper's)."""
    x = np.array(ctx, dtype=float)
    for t in np.flatnonzero(np.isnan(x)):
        if t >= period:
            x[t] = x[t - period]            # in time order, so chains of NaN are filled too
    return x


def batchify(fn, period=None) -> Forecaster:
    """Turn a single-series baseline into one that works on a batch of series.

    period=None for baselines that do not take a period (context_parrot)."""
    if period is None:
        return lambda batch, h: np.array([fn(c, h) for c in batch])
    return lambda batch, h: np.array([fn(c, h, period) for c in batch])
