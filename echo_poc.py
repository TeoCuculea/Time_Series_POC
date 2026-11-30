"""
echo_poc.py — entry point for the "echo of anomalies in TSFMs" experiments.

The actual code lives in the echo/ package (structure described in README.md):
  echo/data.py          synthetic series, anomalies, repairs (NaN, interpolation...)
  echo/metrics.py       echo, interval width, exceedance, bootstrap
  echo/baselines.py     seasonal naive / mean / median, context parroting
  echo/models.py        Chronos-Bolt, Chronos-2, Chronos T5, TimesFM, TiRex, Moirai
  echo/grid.py          the --grid and --grid2 grids
  echo/persistence.py   persistence vs. phase copying, patch boundaries
  echo/masking.py       H3 (masking) and the cost of a false alarm
  echo/plausibility.py  anomaly within / beyond the series' range
  echo/plots.py         all figures
  echo/cli.py           command-line options

Examples:
  python echo_poc.py --grid2 --tsfm --n 100
  python echo_poc.py --main2
"""

from echo import *  # noqa: F401,F403  (so that `from echo_poc import make_series` still works)
from echo.cli import main

if __name__ == "__main__":
    main()
