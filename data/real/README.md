# Real data: German grid load (SMARD series 410)

**Source:** Bundesnetzagentur | SMARD.de, series 410 "Stromverbrauch: Gesamt (Netzlast)",
hourly resolution, in MWh. Licence: **CC BY 4.0**
(https://creativecommons.org/licenses/by/4.0/). Attribution: "Bundesnetzagentur | SMARD.de".

**Regions (5):** DE (Germany), 50Hertz, Amprion, TenneT, TransnetBW (the 4 transmission
zones). DE-LU is left out: it also contains Luxembourg.

**Range:** 2026-01-01 00:00 to 2026-12-03 23:00, Europe/Berlin time; 8,088 hours per
region, no missing value. Downloaded on 4 Dec 2026. The last ~2 weeks are near real time
and may still be revised by SMARD; the pilot uses forecast days up to 27 Nov 2026 only
(docs/REAL_design.md).

**How to rebuild:** `python scripts/fetch_smard.py` (defaults = the range above).

**Files (not in git):** `smard_410_<region>.csv`, columns `utc` (ISO, UTC), `local`
(ISO with the Europe/Berlin offset), `mwh`. Only this README is versioned.
