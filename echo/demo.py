"""Demo for the POC presentation (python echo_poc.py demo): one synthetic series through 3 steps, a pause
(Enter) between them. The same functions and settings as H4 (echo/recurrence.py, h4_test: P = 24, context
8 periods, burst P/2 at 5σ, offset P/5), so each echo printed equals the H4 row of the same series."""

import time
from dataclasses import dataclass

import numpy as np

from .data import layout, make_series, make_twins_repeated, proportional_configs, repair
from .metrics import echo_ratio, split_q
from .models import BY_KEY, LABEL, make_chronos, make_timesfm

DEMO_P, DEMO_AMP, DEMO_FRAC, DEMO_PERIODS = 24, 5, 0.5, 8      # as in h4_test
DEMO_MODELS = ("chronos_bolt_small", "timesfm_2p5")            # the two models of the demo, in this order

# The series: chosen by pick_demo_seed on results/h4/h4/ (Bolt small m = 1 untreated echo in the top quartile,
# then TimesFM m = 8 nan_mask echo closest to its mean); tests/test_demo.py checks it
DEMO_SEED = 63


@dataclass(frozen=True)
class DemoStep:
    """One step: file = figure name (figures/demo/<file>.png); m = occurrences (1 = one-off, 8 = every
    period); remedy, 2 values: untreated / nan_mask (on the most recent occurrence); models = indices into
    the demo's models (0 = Bolt small, 1 = TimesFM); title = the text shown."""
    file: str
    m: int
    remedy: str
    models: tuple
    title: str


# 3 steps, shown in this order
DEMO_STEPS = (
    DemoStep("demo_1_one_off", 1, "untreated", (0,), "one-off anomaly (m = 1), no remedy"),
    DemoStep("demo_2_nan_mask", 1, "nan_mask", (0,), "one-off anomaly (m = 1), nan_mask"),
    DemoStep("demo_3_m8_nan_mask", 8, "nan_mask", (0, 1),
             "recurrent anomaly (m = 8), nan_mask on the most recent occurrence"),
)


def pick_demo_seed(h4_rows, first=DEMO_MODELS[0], second=DEMO_MODELS[1], period=DEMO_P, q=0.75):
    """The demo series from the H4 per-series rows: among the series whose `first` echo at m = 1, untreated
    is in the top quartile (q) - a clear echo - the one whose `second` echo at m = 8, nan_mask is closest to
    that model's mean (its typical loss, not an extreme). Returns the series seed."""
    e = h4_rows[h4_rows.period == period].set_index(["model", "m", "remedy", "series"])["echo"].sort_index()
    clear = e.loc[first, 1, "untreated"]
    other = e.loc[second, 8, "nan_mask"]
    cand = clear[clear >= clear.quantile(q)].index
    return int((other.loc[cand] - other.mean()).abs().idxmin())


def demo_step(f, m, remedy, seed=DEMO_SEED, period=DEMO_P):
    """One model on one step: clean series, anomalous twin (m occurrences, remedy on the most recent),
    forecasts of both in one batch of 2, echo. f: Forecaster. Returns a dict with everything the figure
    needs (series, forecasts, positions) and echo / control (echo_ratio)."""
    cfg = proportional_configs(period, [("burst", DEMO_FRAC)])[0]
    L, off = cfg.L, cfg.offset
    C = DEMO_PERIODS * period
    _, lo, hi = layout(C, period, 1, off, L)
    starts = [layout(C, period, j, off, L)[0] for j in range(1, m + 1)]
    clean = make_series(C, period, seed=seed)
    tw = make_twins_repeated(clean[None], starts, L, "burst", DEMO_AMP, lo, hi)
    x = repair(tw.anom[0], tw.start, L, remedy, period)
    med = split_q(f(np.array([clean, x]), period))[0]
    echo, _, control = echo_ratio(med[1], med[0], lo, hi, tw.inj[0])
    return dict(clean=clean, anom=tw.anom[0], x=x, fc_clean=med[0], fc_anom=med[1], starts=starts, L=L,
                lo=lo, hi=hi, C=C, period=period, remedy=remedy, echo=echo, control=control)


def h4_value(ref, name, m, remedy, seed, period=DEMO_P):
    """The echo of the same series in the H4 rows (ref: DataFrame or None); None if not there."""
    if ref is None:
        return None
    r = ref[(ref.model == name) & (ref.period == period) & (ref.m == m) & (ref.remedy == remedy)
            & (ref.series == seed)]
    return float(r.echo.iloc[0]) if len(r) else None


def run_demo(models, seed=DEMO_SEED, pause=None, out_dir=None, ref=None, steps=DEMO_STEPS):
    """The 3 steps: per step, the echo of each model in the console (next to the H4 value of the same series,
    when ref holds it) and one figure, saved to out_dir (None: figures/demo/). models: {name: Forecaster},
    2 entries, in the order of DemoStep.models; pause: called between steps (None: no pause); ref: the H4
    per-series rows (None: no comparison). Returns [(step file, model name, echo)]."""
    from .plots.demo import close_demo, plot_demo_step
    names = list(models)
    out, fig = [], None
    print(f"series {seed}: P = {DEMO_P}, context {DEMO_PERIODS} periods, burst P/2 at {DEMO_AMP}σ "
          f"(the H4 settings)")
    for i, st in enumerate(steps):
        if i and pause:
            pause(f"Enter: step {i + 1} of {len(steps)} ({st.title}) ")
        print(f"\nstep {i + 1} of {len(steps)}: {st.title}")
        panels = []
        for j in st.models:
            name = names[j]
            d = demo_step(models[name], st.m, st.remedy, seed)
            want = h4_value(ref, name, st.m, st.remedy, seed)
            cmp = "" if want is None else f"  | H4, same series: {want:.3f}"
            print(f"  {LABEL.get(name, name):20s} echo = {d['echo']:.3f} (control {d['control']:.3f}){cmp}")
            panels.append((LABEL.get(name, name), d))
            out.append((st.file, name, d["echo"]))
        close_demo(fig)
        path, fig = plot_demo_step(panels, f"Step {i + 1}: {st.title}", st.file, out_dir=out_dir)
        print(f"  saved: {path}")
    if fig is not None and pause and getattr(fig, "demo_shown", False):
        pause("Enter: close the figure ")
    close_demo(fig)
    return out


def load_demo_models():
    """Bolt small and TimesFM on cuda if available, else cpu. Returns {name: Forecaster}."""
    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"loading {', '.join(LABEL[n] for n in DEMO_MODELS)} on {device} ...", flush=True)
    return {DEMO_MODELS[0]: make_chronos(BY_KEY["small"].chronos_id, device=device),
            DEMO_MODELS[1]: make_timesfm()}


def ask(prompt):
    """input(prompt); on a closed stdin (EOF) it just goes on."""
    try:
        input(prompt)
    except EOFError:
        print()


def main_demo(seed=None):
    """python echo_poc.py demo [--seed N]: load the 2 models, run the 3 steps, print the times. Returns 0."""
    from .paths import read_results
    t0 = time.time()
    models = load_demo_models()
    t_load = time.time() - t0
    print(f"models loaded in {t_load:.1f} s")
    waited = [0.0]

    def pause(prompt):                  # ask(), with the time spent waiting left out of the step time
        t = time.time()
        ask(prompt)
        waited[0] += time.time() - t
    t1 = time.time()
    run_demo(models, seed=DEMO_SEED if seed is None else seed, pause=pause, ref=read_results("h4", DEMO_MODELS))
    print(f"\ntime: models {t_load:.1f} s + steps {time.time() - t1 - waited[0]:.1f} s (without the pauses)")
    return 0
