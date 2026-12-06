"""Fixtures shared by the test modules (pytest loads this file by itself)."""

import numpy as np
import pytest


def _fake_real_data(seed=0):
    """Hourly 2026 series in Europe/Berlin time, the same daily shape in all 5 regions (no file)."""
    import pandas as pd
    from echo.real import REGIONS, TZ
    idx = pd.date_range("2026-01-01", "2026-12-03 23:00", freq="h", tz=TZ)
    rng = np.random.default_rng(seed)
    y = 1000 + 100 * np.sin(2 * np.pi * idx.hour.values / 24) + rng.normal(0, 5, len(idx))
    return {r: pd.Series(y.copy(), index=idx, name=r) for r in REGIONS}


@pytest.fixture(scope="module")
def fake_real():
    from echo.real import candidate_windows
    data = _fake_real_data()
    s = data["TenneT"]
    s.iloc[s.index.get_loc(s.index[(s.index.month == 7) & (s.index.day == 7)][12])] += 5000   # extreme hour
    s.iloc[s.index.get_loc(s.index[(s.index.month == 9) & (s.index.day == 8)][3])] = np.nan   # missing hour
    return data, candidate_windows(data)
