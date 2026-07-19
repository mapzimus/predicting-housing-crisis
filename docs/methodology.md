# Methodology — index construction, in full

This document is the math behind the model. The narrative rationale, policy
context, and literature grounding live in [proposal.md](proposal.md); dataset
provenance lives in [data-dictionary.md](data-dictionary.md). Every constant
here is set in `config/weights.yml` — changing a number and re-running
`make indices maps` is the intended experiment loop.

## 1. Geography and vintages

- **Unit of analysis:** 2020-vintage census tracts, Massachusetts statewide.
  The cartographic boundary file yields **1,613 tract polygons** (a handful of
  water-only tracts are absent from the generalized file; the config's
  expected count of 1,620 refers to the full tabulation set).
- **Current period:** ACS 5-year 2019–2023 (the latest 5-year pooled window).
- **Baseline period:** ACS 5-year 2009–2013, on 2010-vintage tract lines,
  apportioned to 2020 lines (§4).
- **Projection horizon:** ~2030, by explicit trend extrapolation (§4), labeled
  a screening projection, never a forecast.

## 2. Normalization: statewide percentile rank (0–100)

Every indicator is direction-aligned so **higher = more stress / higher
priority**, then converted to its statewide percentile rank scaled 0–100.

Why percentile rather than min–max or z-scores:

1. **Robustness.** Tract-level ACS distributions are heavy-tailed; a single
   outlier tract collapses a min–max scale, and z-scores assume a symmetry
   these variables don't have.
2. **Interpretability.** "92nd percentile of rent burden statewide" is a
   sentence a town planner can use.
3. **Consistency.** CDC/ATSDR SVI publishes its `RPL_*` fields as percentile
   ranks; ingested SVI layers arrive on the same scale as everything else.

The trade-off — percentiles discard magnitude spacing — is accepted for a
screening model and documented here. `normalization: minmax | zscore` remain
available in config for sensitivity runs.

Two kinds of inputs are deliberately **not** re-ranked:

- **Designed scores** (the banded transit score) enter on their native 0–100
  scale so their intentional spacing survives.
- **Natural shares/ranks** (SVI `RPL_*`, EJ area share) are scaled ×100.

## 3. Housing Stress Index (HSI)

Four domains; members are averaged (equal weight) within each domain after
normalization, then domains are combined with the weights below, and the
weighted sum is re-percentiled 0–100.

| Domain | Weight | Members (direction) |
|---|---|---|
| Cost burden | 0.40 | share of renters paying ≥30% of income (↑); share paying ≥50% (↑); median rent ÷ monthly median income (↑) |
| Availability | 0.25 | rental vacancy rate (↓, inverted); share of households >1.00 occupants/room (↑) |
| Trajectory | 0.20 | Δ burden-30 share 2013→2023 (↑); Δ real median rent (↑); Δ real median value (↑) |
| Precarity | 0.15 | poverty rate (↑); unemployment rate (↑) |

Derivations from raw ACS tables (see `config/variables.yml` for codes):

```
pct_rent_burden30 = (B25070_007 + 008 + 009 + 010) / (B25070_001 − B25070_011)
pct_rent_burden50 =  B25070_010                    / (B25070_001 − B25070_011)
rent_to_income    =  B25064_001 / (B19013_001 / 12)
rental_vacancy    =  B25004_002 / (B25004_002 + B25003_003)
pct_overcrowded   =  Σ(B25014: owner & renter >1.00/room) / B25014_001
pct_poverty       =  B17001_002 / B17001_001
pct_unemployed    =  B23025_005 / B23025_003
```

The cost-burden domain dominates by design: rent burden is the
best-established community-level correlate of homelessness rates in the
literature (Colburn & Aldern 2022; Byrne et al. 2013 — full citations in
proposal.md §3).

Weights are an AHP-style judgment set, stated openly as such. Phase 2
(roadmap.md) replaces judgment weights with PCA/regression-informed weights
and publishes a weight-sensitivity table.

## 4. Trend component: the 2013 → 2023 crosswalk

Tract lines were redrawn for 2020, so 2013 values are apportioned onto 2020
geometry with the official Census relationship file
(`tab20_tract20_tract10_st25.txt`):

- Each (2020 tract × 2010 tract) intersection carries its land area
  (`AREALAND_PART`). Weights are each 2010 parent's share of the 2020 tract's
  land: `w = AREALAND_PART / Σ AREALAND_PART per 2020 tract`.
- 1:1 and split tracts therefore inherit their single parent's value exactly;
  merged tracts get an area-weighted mean. **Area-weighting a median is an
  approximation**; it is accepted for trend screening and flagged here.
- Weights renormalize over parents that actually have data, so one suppressed
  parent doesn't drag a mean toward zero.

Dollar variables are put in real terms before differencing. ACS 5-year dollar
estimates are inflation-adjusted to their end year, so the 2013 values are
inflated by the CPI-U ratio 2023/2013 = 304.702 / 232.957 ≈ **1.308** (BLS
annual averages):

```
d_real_rent  = rent_2023  − rent_2013 × 1.308
d_real_value = value_2023 − value_2013 × 1.308
d_rent_burden30 = pct_rent_burden30_2023 − pct_rent_burden30_2013→20   (pp)
```

**Projection (screening only):**

```
x_2030 = x_2023 + 0.7 × (x_2023 − x_2013)
```

0.7 ≈ seven more years at the observed ten-year pace. This is deliberately
the simplest defensible extrapolation; it assumes persistence, nothing else,
and is labeled on every output that uses it. Model-based forecasting is
Phase 3 (roadmap.md).

## 5. Homelessness Pressure Proxy (HPP)

**Honesty first:** homelessness is *observed* only at Continuum-of-Care
level (HUD PIT counts; 11 CoCs in Massachusetts, 29,360 total in the 2024
count). No public dataset measures homelessness by tract. HPP is therefore a
**correlate composite** — a map of where the *community-level risk factors*
identified in the literature stack up, not a map of homeless people. That
disclosure is printed on the map image itself.

| Indicator | Weight | Basis |
|---|---|---|
| Severe rent burden (≥50%) | 0.30 | strongest market-level correlate (Colburn & Aldern 2022; Glynn & Fox 2019) |
| Poverty rate | 0.20 | Byrne et al. 2013 |
| Overcrowding (>1.00/room) | 0.15 | doubled-up precursor proxy |
| Δ real median rent | 0.15 | rent *growth* precedes inflows (Glynn & Fox 2019) |
| SVI socioeconomic theme (RPL_THEME1) | 0.10 | composite vulnerability |
| Rental-market tightness (inverted vacancy) | 0.10 | Quigley & Raphael 2001 |

**Race/ethnicity is excluded from every index input by design.** It appears
only in the Stage-4 equity *validation* overlay (proposal.md §4.1), which asks
whether outputs would distribute benefit equitably — never as an allocation
criterion.

**Calibration diagnostic (not a fit):** population-weighted mean HPP,
aggregated to CoC geography, can be compared against PIT rates per 10k by CoC
(Spearman ρ). With 11 CoCs this is a sanity check, reported as such.

## 6. Supportive-Housing Suitability Index (SUIT)

```
SUIT = 0.45 · NEED + 0.35 · ACCESS + 0.20 · VULN     (then re-percentiled)

NEED   = (0.25·HSI + 0.20·HPP) / 0.45
ACCESS = (0.15·transit + 0.10·multifamily5 + 0.10·employment) / 0.35
VULN   = (0.10·SVI_overall + 0.10·EJ_share) / 0.20
```

- **Transit score** — banded distance (EPSG:26986 meters) from the tract's
  representative point to the nearest MBTA rapid-transit stop (111 stops) or
  commuter-rail station (240 stations, `C_RAILSTAT = Y`), the better of:
  ≤800 m → 100 · ≤1,600 m → 75 · ≤3,200 m → 50 · ≤8,000 m → 25 · else 10;
  commuter-rail scores ×0.85 for lower service frequency.
- **Multifamily fabric** — share of housing units in 5+-unit structures
  (B25024 _006–_009): absorptive capacity, existing multifamily zoning
  precedent.
- **Employment access** — civilian employment rate (B23025_004/_003) as a
  v1 proxy; LEHD LODES job accessibility replaces it in Phase 2.
- **EJ share** — fraction of tract land area inside a MassGIS 2020
  Environmental Justice block-group polygon.

**The 0.35 ACCESS block is the anti-concentration safeguard.** A naive
need-only index would pile investment into already-segregated high-poverty
areas; weighting transit, jobs, and multifamily fabric pulls the surface
toward opportunity-connected locations. Consequence worth naming: regions
whose transit is bus-based (Springfield/PVTA, the RTAs) score lower on ACCESS
than their need warrants because v1 measures rail only — visible in the pilot,
where Springfield tracts lead the HSI top-10 but drop out of the SUIT top
decile. Phase 2 adds GTFS bus networks to correct this known bias.

Collinearity note: HSI and SVI share conceptual ground (poverty,
unemployment); in the pilot they correlate ≈0.5–0.9 depending on mode. The
double-counting is accepted in v1 as deliberate emphasis on socioeconomic
need, and is the first target of the Phase 2 PCA re-weighting.

## 7. Development Probability Index (DPI)

RQ4's screening answer: *where is market-rate growth and permitting momentum
heading?* Same normalization discipline as the other indices; indicator
weights (config `dpi:` block):

| Indicator | Weight | Source |
|---|---|---|
| Job growth 2013→2022 | 0.30 | LEHD LODES8 WAC, blocks→tracts (both years on 2020 geography — no crosswalk needed); denominator floored at 50 jobs so near-empty tracts don't explode |
| County permit rate | 0.20 | Census BPS county annual: 2023 permitted units per 1,000 existing units (ACS B25002 denominator) |
| County permit momentum | 0.10 | Δ permit rate 2013→2023 |
| Population change | 0.20 | tract Δ 2013→2023 (crosswalked) |
| Real value appreciation | 0.10 | Δ real median home value |
| Multifamily fabric | 0.10 | share of units in 5+-unit structures |

**Stated caveat:** permits exist publicly only at county level, so the two
permit indicators are broadcast county→tract — visible as county banding on
the DPI map, and the reason permit weight totals only 0.30. Tract-level
signal comes from LODES, population, and value trends. Municipal permit
scraping (or EOHLC production data) is the Phase 3 upgrade. DPI exists only
in full (keyed) mode.

## 8. Degraded (keyless) mode

Without `CENSUS_API_KEY`, stage 02 records a skip marker and the indices
rebuild from CDC SVI's own ACS-derived fields:

| Full-mode indicator | Degraded substitute (SVI) |
|---|---|
| pct_rent_burden30 / 50 | `EP_HBURD` (cost-burdened households) |
| pct_poverty | `EP_POV150` (<150% poverty) |
| pct_unemployed | `EP_UNEMP` |
| pct_overcrowded | `EP_CROWD` |
| pct_multifamily5 | `EP_MUNIT` (10+ units) |
| employment_rate | inverted `EP_UNEMP` |
| trajectory domain, rent_to_income, vacancy | *dropped; weights renormalize* |

Degraded outputs are labeled "DEGRADED MODE" in `run_meta.json` and on every
map subtitle. The two modes are not comparable — do not mix their outputs.

## 9. No-data rule

Tracts with population < 50, or with > 50% of population in group quarters
(dorms, prisons — their ACS housing economics are not market signals), are
masked to a **dedicated gray no-data class with its own legend entry** (16
tracts, 1.0%, in the degraded pilot). They are never silently dropped and
never blended into the color ramp.

## 10. Cartographic specification

Per the classification discipline in the repo owner's mapping practice:

- **Projection:** EPSG:26986 (NAD83 / Massachusetts Mainland State Plane,
  meters) — the MassGIS statewide convention. Island tracts render correctly;
  the Island zone (26987) difference is negligible at statewide scale.
- **Classification:** 5 quantile classes for index maps (indices are
  near-uniform after percentile scoring, so quantile legends stay honest).
- **Diverging maps** (trend deltas): manual symmetric breaks centered on 0,
  bounded by the robust 5th/95th percentile magnitude, `RdBu_r` (red =
  worsening). Quantiles would hide the sign; centering on the median would
  lie about direction.
- Unit and vintage named in every title; screening-model caption and data
  credits on every image; county boundaries overlaid; 300-dpi archival PNG +
  `_web` PNG per map.

## 11. Stage-3 optimization demo (maximal coverage)

A small Maximal Covering Location Problem over the suitability surface
(Church & ReVelle 1974 [verify]):

```
max  Σ_i demand_i · y_i
s.t. Σ_j x_j = p                     (p = 25 sites)
     y_i ≤ Σ_{j ∈ N_i} x_j           (N_i = candidates within 5 km of tract i)
     x_j, y_i ∈ {0,1}
```

Candidates = top suitability quintile (318 tracts in the pilot); demand =
burden-weighted renter households (full mode) or SVI cost-burdened population
(degraded); solved with CBC via PuLP in seconds. In the degraded pilot, 25
sites cover 57.9% of statewide demand within 5 km. This is a demo of the
workflow's Stage 3 — budgets, capacities, and phasing belong to Phase 2.

## 12. Known limitations (methodological)

1. **Ecological inference:** every result describes places, not people; a
   high-HPP tract contains no information about any individual.
2. **MAUP:** tract-level patterns need not survive re-aggregation; the unit
   is named on every output.
3. **PIT ground truth is coarse** (11 CoCs) and PIT itself undercounts
   (single-night, visible homelessness).
4. **Rail-only transit measurement** in v1 (bus-served regions penalized —
   see §6).
5. **Judgment weights** pending Phase 2 sensitivity and statistical
   re-estimation.
6. **Linear extrapolation** assumes persistence; policy shocks (e.g., MBTA
   Communities Act buildout) are exactly what it cannot see.

Ethical framing, equity commitments, and the full limitations discussion are
in proposal.md §4.6.
