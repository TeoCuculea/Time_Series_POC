"""Download SMARD series 410 (hourly grid load, MWh) for the 5 German regions -> data/real/.

Source: Bundesnetzagentur | SMARD.de, CC BY 4.0 (see data/real/README.md). Only requests
to www.smard.de, generic User-Agent. The CSVs stay local (data/ is git-ignored).

Usage:  python scripts/fetch_smard.py [--start 2026-01-01] [--end 2026-12-03]
  --start / --end: first / last calendar day kept, Europe/Berlin time (end inclusive);
  the defaults are the range of the real-data pilot (docs/REAL_design.md).
Output: data/real/smard_410_<region>.csv, columns utc, local (Europe/Berlin), mwh.
"""

import argparse
import json
import os
import urllib.request

import pandas as pd

BASE = "https://www.smard.de/app/chart_data/410"
# 5 regions: Germany + the 4 transmission zones (DE-LU is left out: it contains Luxembourg)
REGIONS = ("DE", "50Hertz", "Amprion", "TenneT", "TransnetBW")
UA = {"User-Agent": "python-urllib (research script)"}
TZ = "Europe/Berlin"


def get(url):
    """Raw bytes of one SMARD JSON file (timeout 30 s)."""
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as f:
        return f.read()


def fetch_region(region, start, end):
    """Hourly series of one region in [start, end], hourly index in Europe/Berlin time.

    index_hour.json lists the weekly files (timestamp in ms of each week's start); we read
    those that can overlap the range. Returns (series, bytes downloaded)."""
    weeks = json.loads(get(f"{BASE}/{region}/index_hour.json"))["timestamps"]
    lo_ms = int(start.tz_convert("UTC").value // 10**6) - 7 * 86400000
    hi_ms = int(end.tz_convert("UTC").value // 10**6)
    pairs, nbytes = [], 0
    for t in (w for w in weeks if lo_ms <= w <= hi_ms):
        raw = get(f"{BASE}/{region}/410_{region}_hour_{t}.json")
        nbytes += len(raw)
        pairs += json.loads(raw)["series"]
    s = pd.Series({pd.Timestamp(a, unit="ms", tz="UTC"): b for a, b in pairs}, dtype=float).sort_index()
    s.index = s.index.tz_convert(TZ)
    s = s[(s.index >= start) & (s.index <= end)]
    last = s.dropna().index.max()           # future hours come as null: cut after the last value
    s = s[s.index <= last]
    return s.reindex(pd.date_range(s.index.min(), last, freq="h")), nbytes


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--start", default="2026-01-01")
    p.add_argument("--end", default="2026-12-03")
    p.add_argument("--out", default="data/real")
    a = p.parse_args()
    start = pd.Timestamp(a.start, tz=TZ)
    end = pd.Timestamp(a.end, tz=TZ) + pd.Timedelta(hours=23)   # last day inclusive
    os.makedirs(a.out, exist_ok=True)
    total_json, total_csv = 0, 0
    for r in REGIONS:
        s, nb = fetch_region(r, start, end)
        path = os.path.join(a.out, f"smard_410_{r}.csv")
        pd.DataFrame({"utc": s.index.tz_convert("UTC").strftime("%Y-%m-%dT%H:%MZ"),
                      "local": s.index.strftime("%Y-%m-%dT%H:%M%z"),
                      "mwh": s.values}).to_csv(path, index=False)
        size = os.path.getsize(path)
        total_json, total_csv = total_json + nb, total_csv + size
        print(f"{r:10s} hours {len(s):5d}  {s.index.min():%Y-%m-%d %H:%M} .. {s.index.max():%Y-%m-%d %H:%M} "
              f"(Europe/Berlin)  missing {int(s.isna().sum())}  min {s.min():.0f} max {s.max():.0f} MWh  "
              f"-> {path} ({size / 1e3:.0f} kB)")
    print(f"downloaded {total_json / 1e6:.2f} MB JSON; on disk {total_csv / 1e6:.2f} MB CSV")


if __name__ == "__main__":
    main()
