"""echo — first experiment for the topic "the echo of anomalies in the TSFM context".

The idea, in short:
  1. Generate a clean seasonal series (period P).
  2. Make a copy (the "twin") with an anomaly injected in the CONTEXT,
     k periods before the forecast origin.
  3. Forecast both versions with the same model.
  4. Difference between the two forecasts = the effect of the anomaly.
     If the model "copies" the anomaly, the difference appears exactly at
     the phase where the anomaly would fall if it repeated after k periods.
     That is the ECHO.

Echo ratio = mean of (anomaly_forecast - clean_forecast) over the echo
window, divided by the anomaly's amplitude.
  ≈ 1  -> the model repeats the whole anomaly (like seasonal naive)
  ≈ 0  -> the model ignores it
"""

from .data import *  # noqa: F401,F403
from .metrics import *  # noqa: F401,F403
from .baselines import *  # noqa: F401,F403
from .models import *  # noqa: F401,F403
from .grid import *  # noqa: F401,F403
from .persistence import *  # noqa: F401,F403
from .masking import *  # noqa: F401,F403
from .plausibility import *  # noqa: F401,F403
from .plots import *  # noqa: F401,F403
