"""The model registry (echo/models.py, MODELS) reproduces exactly the dicts and lists it replaced
(step 3b a, 6 Dec 2026). The old values are copied verbatim from the code before the change (commit 038e642).

Run from the repo root:  python -m pytest -q
"""

import os

import pytest

from echo import models, plots, real, recurrence
from echo.models import BY_KEY, LABEL, MODELS, NAN_RULE, SHORT

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# echo/models.py
OLD_CHRONOS_MODELS = {
    "small": ("chronos_bolt_small", "amazon/chronos-bolt-small"),
    "base": ("chronos_bolt_base", "amazon/chronos-bolt-base"),
    "c2": ("chronos_2", "amazon/chronos-2"),
}
OLD_TSFM_NAMES = {"small": "chronos_bolt_small", "base": "chronos_bolt_base", "c2": "chronos_2",
                  "timesfm": "timesfm_2p5", "tirex": "tirex", "t5": "chronos_t5_small", "moirai": "moirai_2_small"}
# echo/cli.py: --tsfm alone
OLD_DEFAULT = ["small", "base", "c2", "timesfm", "tirex"]
# echo/plots.py (since step 3b b: the package echo/plots/)
OLD_TSFM_STYLE = {
    "chronos_bolt_small": ("Chronos-Bolt small", "#2a78d6", "o"),
    "chronos_bolt_base": ("Chronos-Bolt base", "#eb6834", "s"),
    "chronos_2": ("Chronos-2", "#1baf7a", "^"),
    "timesfm_2p5": ("TimesFM 2.5", "#eda100", "v"),
    "tirex": ("TiRex", "#e87ba4", "P"),
    "chronos_t5_small": ("Chronos T5 small", "#008300", "X"),
    "moirai_2_small": ("Moirai 2.0 small", "#6250d6", "*"),
}
OLD_REAL_B_ORDER = ("chronos_bolt_small", "chronos_bolt_base", "chronos_2", "tirex", "chronos_t5_small",
                    "moirai_2_small", "timesfm_2p5")
# echo/recurrence.py
OLD_NAN_HANDLING = {
    "chronos_bolt_small": "native", "chronos_bolt_base": "native", "chronos_2": "native",
    "chronos_t5_small": "native", "tirex": "native",
    "moirai_2_small": "causal_mean_fill", "timesfm_2p5": "linear_interp",
    "seasonal_naive": "seasonal_fill", "context_parrot": "seasonal_fill",
    "parrot_fullP": "seasonal_fill", "seasonal_mean": "nan_aware", "seasonal_median": "nan_aware",
}
# echo/real.py B_NATIVE = scripts/make_doc.py B_NATIVE_ORDER = scripts/check_doc_numbers.py NATIVE_NAN, nat_b
OLD_B_NATIVE = ("chronos_bolt_small", "chronos_bolt_base", "chronos_2", "tirex", "chronos_t5_small")
# scripts/make_doc.py NAMES (check_doc_numbers.py NAMES = the same pairs, swapped)
OLD_DOC_NAMES = [("chronos_bolt_small", "Chronos-Bolt small"), ("chronos_bolt_base", "Chronos-Bolt base"),
                 ("chronos_2", "Chronos-2"), ("timesfm_2p5", "TimesFM 2.5"), ("tirex", "TiRex"),
                 ("chronos_t5_small", "Chronos T5 small"), ("moirai_2_small", "Moirai 2.0 small")]
# scripts/make_doc.py label (5.8) = scripts/check_doc_numbers.py short_ro
OLD_SHORT = {"chronos_bolt_base": "Bolt base", "chronos_bolt_small": "Bolt small", "chronos_2": "Chronos-2",
             "timesfm_2p5": "TimesFM", "tirex": "TiRex", "moirai_2_small": "Moirai"}


def make_doc_values(*names):
    """The top-level assignments `names` of scripts/make_doc.py, evaluated with its echo.models import
    (the script builds the docx at import, so only these statements run)."""
    import ast
    src = open(os.path.join(ROOT, "scripts", "make_doc.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    keep = [n for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == "echo.models"]
    keep += [n for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1
             and isinstance(n.targets[0], ast.Name) and n.targets[0].id in names]
    ns = {}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "make_doc.py", "exec"), ns)
    return [ns[n] for n in names]


def check_doc_module():
    """scripts/check_doc_numbers.py as a module (its checks run only in main())."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("_check_doc_numbers",
                                                  os.path.join(ROOT, "scripts", "check_doc_numbers.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_registry_reproduces_the_model_dicts():
    """CLI names, CSV names, loaders, --chronos, --tsfm alone, figure style, NaN handling, the rule."""
    assert models.CHRONOS_MODELS == OLD_CHRONOS_MODELS
    assert list(models.CHRONOS_MODELS) == list(OLD_CHRONOS_MODELS)
    assert {k: n for k, (n, _) in models.TSFM_MODELS.items()} == OLD_TSFM_NAMES
    assert list(models.TSFM_MODELS) == list(OLD_TSFM_NAMES)                  # the order of --tsfm loads
    assert all(callable(load) for _, load in models.TSFM_MODELS.values())
    assert list(models.DEFAULT_KEYS) == OLD_DEFAULT
    assert list(plots.TSFM_STYLE.items()) == list(OLD_TSFM_STYLE.items())   # order = order of the panels
    assert plots.REAL_B_ORDER == OLD_REAL_B_ORDER
    assert models.NAN_HANDLING == OLD_NAN_HANDLING and recurrence.NAN_HANDLING == OLD_NAN_HANDLING
    assert NAN_RULE == OLD_B_NATIVE and real.B_NATIVE == OLD_B_NATIVE
    assert NAN_RULE == tuple(m.name for m in MODELS if m.nan == "native")   # the rule = native NaN
    assert {n: SHORT[n] for n in OLD_SHORT} == OLD_SHORT
    assert [(m.name, LABEL[m.name]) for m in MODELS] == OLD_DOC_NAMES
    assert {m.key for m in MODELS if m.venv == ".venv-moirai"} == {"moirai"}
    assert BY_KEY["small"].chronos_id == OLD_CHRONOS_MODELS["small"][1]


def test_doc_scripts_read_the_registry():
    """make_doc.py and check_doc_numbers.py get the same names, labels and native-NaN models as before."""
    names, native = make_doc_values("NAMES", "B_NATIVE_ORDER")
    assert names == OLD_DOC_NAMES
    assert native == OLD_B_NATIVE
    check = check_doc_module()
    assert check.NAMES == [(label, name) for name, label in OLD_DOC_NAMES]
    assert check.NATIVE_NAN == list(OLD_B_NATIVE)


@pytest.mark.parametrize("key", list(OLD_TSFM_NAMES))
def test_loader_calls_the_old_wrapper(key, monkeypatch):
    """Each loader calls the same wrapper with the same arguments as before (no model is loaded)."""
    calls = []
    for fn in ("make_chronos", "make_timesfm", "make_tirex", "make_chronos_t5", "make_moirai"):
        monkeypatch.setattr(models, fn, lambda *a, fn=fn, **k: calls.append((fn, a, k)))
    models.TSFM_MODELS[key][1]()
    old = {"small": ("make_chronos", ("amazon/chronos-bolt-small",), {}),
           "base": ("make_chronos", ("amazon/chronos-bolt-base",), {}),
           "c2": ("make_chronos", ("amazon/chronos-2",), {}),
           "timesfm": ("make_timesfm", (), {}), "tirex": ("make_tirex", (), {}),
           "t5": ("make_chronos_t5", (), {}), "moirai": ("make_moirai", (), {})}
    assert calls == [old[key]]
