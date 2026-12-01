"""Reference models without GPU: seasonal naive / mean / median, context parroting."""

import numpy as np

from .models import Forecaster


def seasonal_naive(ctx, h, period):
    """Repeat the last period. Expected echo: 1 at k=1, 0 at k=2."""
    last = ctx[-period:]
    reps = int(np.ceil(h / period))
    return np.tile(last, reps)[:h]


def seasonal_mean(ctx, h, period):
    """Per-phase mean over all periods in the context.
    Expected echo ≈ 1 / (number of periods in the context)."""
    n_per = len(ctx) // period
    tail = ctx[-n_per * period:].reshape(n_per, period)
    prof = tail.mean(axis=0)
    reps = int(np.ceil(h / period))
    return np.tile(prof, reps)[:h]


def seasonal_median(ctx, h, period):
    """Robust variant: per-phase median. Expected echo ≈ 0."""
    n_per = len(ctx) // period
    tail = ctx[-n_per * period:].reshape(n_per, period)
    prof = np.median(tail, axis=0)
    reps = int(np.ceil(h / period))
    return np.tile(prof, reps)[:h]


def context_parrot(ctx, h, period, D=10):
    """Context parroting (Zhang & Gilpin, Algorithm 1), no trainable parameters.

    1. Query = the last D points of the context.
    2. Find the length-D window in the context closest (Euclidean distance)
       to the query, among windows followed by at least one full period
       (so the copy never has to be tiled from a short tail).
    3. Copy what followed that window, repeating up to h points.

    Why it matters here: if the match falls one period back, the copy
    includes the anomaly from one period ago (echo = 1); if it falls earlier,
    it does not (echo = 0). So the per-series echo is "all or nothing".
    """
    L = len(ctx)
    query = ctx[L - D:]
    best_end, best_dist = None, np.inf
    for end in range(D, L - period + 1):  # window ctx[end-D:end]; at least `period` points follow
        dist = np.sum((ctx[end - D:end] - query) ** 2)
        if dist < best_dist:
            best_dist, best_end = dist, end
    cont = ctx[best_end:]                # everything that followed the match
    reps = int(np.ceil(h / len(cont)))
    return np.tile(cont, reps)[:h]


def batchify(fn, period) -> Forecaster:
    """Turn a single-series baseline into one that works on a batch of series."""
    return lambda batch, h: np.array([fn(c, h, period) for c in batch])
