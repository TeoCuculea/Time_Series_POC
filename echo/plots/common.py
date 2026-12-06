"""What every figure shares: save_fig (fixed metadata), the colours of the validated palette and the
model styles (from the registry, echo/models.py)."""

from ..models import MODELS


# Colours from the validated palette (blue / orange are distinguishable for
# colour-blind readers too); text and reference lines stay grey.
C_CLEAN, C_ANOM = "#2a78d6", "#eb6834"


C_INK, C_MUTED, C_GRID = "#0b0b0b", "#52514e", "#e4e3df"

# Figure folders: echo/paths.py (FIG_DIRS, fig_path), with the results folders


def save_fig(fig, out, dpi=150):
    """Save a PNG with fixed metadata (no matplotlib version): the same data give the same bytes.
    fig: matplotlib figure; out: path (its folder is created); dpi: 150 for every figure."""
    import os
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out, dpi=dpi, metadata={"Software": None})


# Models shown in colour: CSV name -> (display name, colour, marker), from the registry (echo/models.py)
TSFM_STYLE = {m.name: (m.label, m.color, m.marker) for m in MODELS}


H1_THRESHOLD = 0.3


def _f2(v):
    """Two decimals, without "-0.00"."""
    return f"{v + 0.0:.2f}" if round(v, 2) != 0 else "0.00"


def _style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(C_MUTED)
    ax.tick_params(colors=C_MUTED, labelsize=8)
    ax.grid(axis="y", color=C_GRID, lw=0.8)
    ax.set_axisbelow(True)
