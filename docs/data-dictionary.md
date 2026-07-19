# Data dictionary — provenance, terms, and access notes

Every dataset the pipeline touches, with the exact URL it downloads, the
fields used, and the gotchas discovered while wiring it up. All endpoints
verified live **2026-07-18**. URLs live in `config/variables.yml`; raw files
land in `data/raw/` (gitignored, ~25 MB total); nothing here requires
registration except the free Census API key.

---

## 1. ACS 5-Year Estimates (current: 2019–2023)

- **Agency:** U.S. Census Bureau
- **Access:** API — `https://api.census.gov/data/2023/acs/acs5`
- **Auth:** free API key (`https://api.census.gov/data/key_signup.html`),
  read from `CENSUS_API_KEY` in `.env` or the environment. Keyless access is
  throttled per-IP and reliably fails from shared/cloud egress IPs.
- **Geography:** all MA tracts in one call (`for=tract:*&in=state:25`)
- **Fields:** ~34 variables across B01003, B26001, B11001, B19013, B25064,
  B25077, B25070, B25002/03/04, B17001, B23025, B25014, B25024 — full
  code→name table in `config/variables.yml`; derived rates in
  `docs/methodology.md` §3
- **Gotchas:** API returns everything as strings (cast numerics); sentinel
  values ≤ −111111111 mean suppressed/NA (nulled on ingest); GEOIDs are
  strings, always. Raw responses cached under `data/raw/acs/` so re-runs are
  offline.
- **Role:** primary indicator source for HSI/HPP/SUIT (full mode)
- **Terms:** public domain (U.S. government work)

## 2. ACS 5-Year Estimates (baseline: 2009–2013)

- Same API, `https://api.census.gov/data/2013/acs/acs5`, same variable list
  (pre-flighted against that vintage's `variables.json` before querying).
- **Gotcha:** older vintages reject statewide tract queries — the pipeline
  loops the 14 counties with `in=state:25%20county:XXX`.
- **Geography vintage:** 2010 tract lines → crosswalked (dataset 4).
- **Role:** trend baselines (Δ 2013→2023, ~2030 screening extrapolation)

## 3. Cartographic boundary shapefiles (2023)

- **Agency:** U.S. Census Bureau (GENZ / cartographic boundary program)
- **Tracts:** `https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_25_tract_500k.zip`
  (648 KB, 1,613 polygons)
- **Counties:** `https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_500k.zip`
  — **national file only** (the per-state county file 404s); filtered to
  `STATEFP == "25"` on read
- **Why cartographic, not TIGER/Line:** generalized 1:500k lines clipped to
  shoreline — coastal tracts look right on maps and files are ~10× smaller.
  Distances computed from these representative points inherit generalization
  error that is negligible against 800 m+ transit bands.
- **Role:** geometry for joins, transit distances, EJ overlay, every map
- **Terms:** public domain

## 4. 2010→2020 tract relationship file

- **Agency:** U.S. Census Bureau
- **URL:** `https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/tab20_tract20_tract10_st25.txt`
- **Format:** pipe-delimited text; key fields `GEOID_TRACT_20`,
  `GEOID_TRACT_10`, `AREALAND_PART`
- **Role:** area-weighted apportionment of 2013 baselines onto 2020 tract
  lines (methodology §4)
- **Terms:** public domain

## 5. HUD Point-in-Time (PIT) counts, 2007–2024

- **Agency:** HUD (huduser.gov)
- **URL:** `https://www.huduser.gov/portal/sites/default/files/xls/2007-2024-PIT-Counts-by-CoC.xlsb`
- **Format gotchas (both verified):** the file is **`.xlsb`** (binary
  workbook — pandas needs `engine="pyxlsb"`; the widely-cited `.xlsx` URL
  404s), and huduser.gov's AWS WAF challenges non-browser user agents — the
  downloader sends a Firefox UA. Mirror if the URL rots: DataLumos project
  222981.
- **Geography:** Continuum of Care (11 CoCs cover Massachusetts)
- **Fields used:** `CoC Number`, `Overall Homeless` (per-year sheets)
- **Role:** validation/context only — **never** a tract-level input, because
  no tract-level homelessness measure exists. 2024 MA total: **29,360**
  (matches the published AHAR state figure).
- **Terms:** public domain

## 6. CDC/ATSDR Social Vulnerability Index 2022 (tracts)

- **Agency:** CDC / ATSDR
- **URL:** `https://svi.cdc.gov/Documents/Data/2022/csv/states/Massachusetts.csv`
  (~1.2 MB, no registration)
- **Fields used:** `FIPS` (11-digit tract, string!), `RPL_THEMES` (overall
  percentile), `RPL_THEME1` (socioeconomic), `E_TOTPOP`, and the ACS-derived
  `EP_HBURD`, `EP_POV150`, `EP_UNEMP`, `EP_CROWD`, `EP_MUNIT` percents that
  power degraded mode
- **Gotcha:** sentinel **−999** for suppressed values (nulled on ingest)
- **Role:** vulnerability inputs (SVI ranks); complete fallback indicator set
  in keyless degraded mode
- **Terms:** public domain; cite "CDC/ATSDR Social Vulnerability Index 2022"

## 7. MassGIS — MBTA rapid transit

- **URL:** `https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/shapefiles/state/mbta_rapid_transit.zip`
- **Layers:** `MBTA_NODE.shp` (stops; fields STATION/LINE/TERMINUS/ROUTE) and
  `MBTA_ARC.shp` (lines)
- **CRS:** ships in EPSG:26986 already
- **Role:** rapid-transit distance bands (ACCESS block); line overlay on the
  priority map
- **Terms:** free MassGIS data; credit "Bureau of Geographic Information
  (MassGIS), Commonwealth of Massachusetts"

## 8. MassGIS — Trains (commuter rail)

- **URL:** `https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/shapefiles/state/trains.zip`
- **Layers:** `TRAINS_NODE.shp` — stations filtered on **`C_RAILSTAT = "Y"`**
  (240 commuter-rail stations); `TRAINS_ARC.shp` for map overlay (filtered on
  `COMMRAIL = "Y"` where present)
- **Role:** commuter-rail distance bands (×0.85 frequency factor)
- **Terms:** as above (MassGIS credit)

## 9. MassGIS — 2020 Environmental Justice populations

- **URL:** `https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/shapefiles/census2020/ej2020.zip`
  (~12 MB)
- **Layer:** `EJ_POLY.shp` — block-group polygons that **meet** EJ criteria
  (income / minority / English isolation, per the 2021 MA climate law
  definitions). The layer contains only qualifying block groups, so the tract
  metric is an **area share**: EJ∩tract area ÷ tract area (no denominator
  layer needed).
- **Role:** `ej_share` in the vulnerability block; Stage-4 equity validation
- **Terms:** MassGIS credit as above

## 10. LEHD LODES8 Workplace Area Characteristics (2013 & 2022)

- **Agency:** U.S. Census Bureau, LEHD program
- **URLs:** `https://lehd.ces.census.gov/data/lodes/LODES8/ma/wac/ma_wac_S000_JT00_{2013,2022}.csv.gz`
  (~1.1–1.2 MB each)
- **Geography:** 2020 census blocks — LODES8 publishes *all* years on 2020
  geography, so 2013 vs 2022 needs no crosswalk; blocks aggregate to tracts by
  GEOID prefix (first 11 chars of `w_geocode`)
- **Fields used:** `w_geocode`, `C000` (total jobs)
- **Role:** tract job growth 2013→2022, the highest-weighted DPI indicator;
  99.4% tract coverage in the pilot (3.27M → 3.57M statewide jobs)
- **Gotcha:** growth denominators floored at 50 jobs so near-empty tracts
  don't produce explosive ratios
- **Terms:** public domain

## 11. Census Building Permits Survey (county annual, 2013 & 2023)

- **Agency:** U.S. Census Bureau
- **URLs:** `https://www2.census.gov/econ/bps/County/co{2013,2023}a.txt`
- **Format gotchas:** two stacked header rows with group labels offset over
  the middle column of each Bldgs/Units/Value triple, ragged row widths, and
  latin-1 encoding — the stage-08 parser pads widths and matches the
  `FIPS State`/`FIPS County` pair explicitly
- **Fields used:** county FIPS + the four size-class `Units` columns
  (1, 2, 3–4, 5+ units)
- **Role:** county permitted-units rate (per 1,000 existing units, ACS B25002
  denominator) and its 2013→2023 momentum — broadcast county→tract for DPI,
  an ecological simplification stated in methodology §7
- **Terms:** public domain

---

## Deferred datasets (documented candidates, not in v1)

| Dataset | Why deferred |
|---|---|
| HUD CHAS (tract housing problems) | awkward table structure, 2-year vintage lag; adds depth-of-need detail later |
| GTFS bus networks (MBTA + RTAs) | corrects the rail-only ACCESS bias (methodology §6); Phase 2 |
| EOHLC Chapter 40B Subsidized Housing Inventory | municipal XLSX with format churn; existing-supply overlay later |
| FEMA NFHL flood layers | multi-GB geometry; climate screens in Phase 4 |
| Eviction Lab | data-use agreement required |
| OSM services POIs (Overpass) | ODbL share-alike bookkeeping; easy Phase 2 add |
