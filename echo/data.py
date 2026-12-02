"""Synthetic series generation and anomaly injection."""

from dataclasses import dataclass

import numpy as np


def make_series(n, period, noise=0.1, seed=0, shift=0):
    """Seasonal series: sine + one harmonic + Gaussian noise. Amplitude ~1.

    shift (default 0 = same as before): shifts the WHOLE waveform by `shift`
    steps, without changing its shape and without changing the noise. Used to
    place the anomaly on a trough / slope / peak without moving it in time."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) + shift
    phase = rng.uniform(0, 2 * np.pi)
    y = np.sin(2 * np.pi * t / period + phase) + 0.3 * np.sin(4 * np.pi * t / period)
    return y + noise * rng.standard_normal(n)


def series_scale(y, sd_method="std", period=None):
    """The series' scale σ, the unit of the anomaly amplitude.

    "std": standard deviation of the whole series (synthetic data, default).
    "mad": 1.4826 · MAD(y[t] − y[t−P]), robust: the seasonal differences remove
           the cycle, and the median ignores anomalies already in a real series
           (1.4826 makes it equal to the std for Gaussian noise)."""
    if sd_method == "std":
        return y.std()
    if sd_method == "mad":
        if period is None:
            raise ValueError('sd_method="mad" needs the period')
        x = y[period:] - y[:-period]
        return 1.4826 * np.median(np.abs(x - np.median(x)))
    raise ValueError(sd_method)


def inject(y, start, length, kind, amp, sd_method="std", period=None):
    """Return a COPY of the series with the anomaly injected in [start, start+length).

    kind:
      'spike'   -> a single raised point (length ignored, 1 is used)
      'burst'   -> a raised block of `length` points
      'level'   -> raised level over `length` points, then back to normal
      'pattern' -> the seasonal shape is flipped over `length` points
                   (mean deviation is ~0, so the echo ratio does not apply;
                    use correlation for this kind, later)
    amp is in units of the series' scale σ (see series_scale; period is needed
    only for sd_method="mad").
    """
    y2 = y.copy()
    sd = series_scale(y, sd_method, period)
    if kind == "spike":
        y2[start] += amp * sd
    elif kind == "burst":
        # bell shape, like a real event, not a rectangle
        w = np.hanning(length + 2)[1:-1]
        y2[start:start + length] += amp * sd * w
    elif kind == "level":
        y2[start:start + length] += amp * sd
    elif kind == "pattern":
        seg = y2[start:start + length]
        y2[start:start + length] = seg.mean() - (seg - seg.mean())
    else:
        raise ValueError(kind)
    return y2


@dataclass
class TwinBatch:
    """A batch of twins: each clean series and the same series with the anomaly.

    clean, anom: (n_series, C); inj: (n_series,) = mean deviation actually injected
    (the echo denominator); start: anomaly start in the context;
    [lo, hi): echo window in the horizon."""
    clean: np.ndarray
    anom: np.ndarray
    inj: np.ndarray
    start: int
    lo: int
    hi: int


def make_twins(clean, start, L, kind, amp, lo, hi, sd_method="std", period=None):
    """Build the anomalous twins of the GIVEN clean series (synthetic or real).

    amp: one amplitude for all series, or one per series (list / array).
    start, lo, hi usually come from layout(); sd_method / period go to inject()."""
    clean = np.asarray(clean)
    amps = [amp] * len(clean) if np.ndim(amp) == 0 else amp
    anom = np.array([inject(y, start, L, kind, a, sd_method, period)
                     for y, a in zip(clean, amps)])
    # denominator = the mean deviation actually injected (not the peak),
    # so that seasonal naive gives exactly 1 for bursts too; one value per series
    inj = (anom[:, start:start + L] - clean[:, start:start + L]).mean(axis=1)
    return TwinBatch(clean, anom, inj, start, lo, hi)


def make_twins_repeated(clean, starts, L, kind, amp, lo, hi):
    """Like make_twins, but the same anomaly appears at every start in `starts` (H4).

    σ comes from the CLEAN series, so all occurrences have the same absolute shape
    (injecting one after another would raise the std after the first one).
    starts[0] = the most recent occurrence: TwinBatch.start and inj refer to it."""
    clean = np.asarray(clean)
    anom = clean.copy()
    for s in starts:
        anom += np.array([inject(y, s, L, kind, amp) for y in clean]) - clean
    s0 = starts[0]
    inj = (anom[:, s0:s0 + L] - clean[:, s0:s0 + L]).mean(axis=1)
    return TwinBatch(clean, anom, inj, s0, lo, hi)


def layout(context_len, period, k, offset, length):
    """Position of the anomaly in the context and of the echo window in the horizon.

    The anomaly starts `offset` steps after the start of the period that lies
    k periods before the forecast origin. The expected echo falls in the
    horizon at the same offset (k periods later the phase is the same).
    """
    start = context_len - k * period + offset
    echo_lo = offset            # index in the horizon (0 = first forecast step)
    echo_hi = offset + length
    assert start >= 0, "context too short for k periods"
    return start, echo_lo, echo_hi


@dataclass(frozen=True)
class AnomalyConfig:
    """One anomaly shape: kind ("spike" / "burst" / "level"), length L in steps,
    offset = steps after the start of its period (also where the echo window starts)."""
    kind: str
    L: int
    offset: int


def proportional_configs(period, kinds_fracs, offset_frac=0.2):
    """Anomalies with length as a FRACTION of the period: (kind, frac) -> AnomalyConfig.

    The offset is proportional too (P/5), but we shrink it if the anomaly
    would no longer fit in the period: at k=1 it would run past the forecast
    origin and be cut off without any error. At L = P, the offset becomes 0."""
    out = []
    for kind, frac in kinds_fracs:
        L = max(1, round(frac * period))
        off = min(round(offset_frac * period), period - L)
        out.append(AnomalyConfig(kind, L, off))
    return out


def repair(y, start, L, how, period):
    """Copy of the series in which segment [start, start+L) is "repaired".

    how (6 values):
      'untreated'     -> nothing (reference: the echo without intervention)
      'nan_mask'      -> the segment becomes NaN; the model treats it as missing
      'interp'        -> linear interpolation between the segment's neighbours
      'seasonal'      -> the segment is copied from the previous period
      'seasonal_med3' -> per point, the median of the same phase over the last
                         3 periods (robust if one of them has its own anomaly;
                         needs start >= 3 * period)
      'nan_mask_center50' -> NaN only on the central half (imprecise detector:
                         the anomaly's edges stay in the series)
    Note: for nan_mask, interp and seasonal the anomaly disappears completely, so
    the repaired series is identical to the clean twin repaired the same way. The
    remaining echo = the cost of the gap."""
    y2 = y.copy()
    if how == "untreated":
        return y2
    if how == "nan_mask":
        y2[start:start + L] = np.nan
    elif how == "interp":
        a, b = y2[start - 1], y2[start + L] if start + L < len(y2) else y2[start - 1]
        y2[start:start + L] = np.linspace(a, b, L + 2)[1:-1]
    elif how == "seasonal":
        y2[start:start + L] = y2[start - period:start - period + L]
    elif how == "seasonal_med3":
        assert start >= 3 * period, "seasonal_med3 needs 3 periods before the segment"
        prev = np.stack([y[start - j * period:start - j * period + L] for j in (1, 2, 3)])
        y2[start:start + L] = np.median(prev, axis=0)
    elif how == "nan_mask_center50":
        q = L // 4
        y2[start + q:start + L - q] = np.nan
    else:
        raise ValueError(how)
    return y2
