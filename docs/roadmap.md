# Roadmap

Each phase removes a stated limitation of the previous one (see
[methodology.md](methodology.md) §11) without changing the contract:
places, not people; screening, not prophecy.

## Phase 1 — Massachusetts tract pilot ✅ (this repository)

- Nine-layer open-data pipeline (`make all`), idempotent and key-optional
- Housing Stress Index, Homelessness Pressure Proxy, Supportive-Housing
  Suitability Index on 1,613 tracts (2020 lines), full + degraded modes
- 2013→2023 trend crosswalk with ~2030 screening extrapolation
- Five publication choropleths (EPSG:26986) + maximal-coverage MCLP demo
- Validation battery (tract counts, join losses, statewide-median
  cross-checks, PIT reconciliation: 29,360 = 2024 MA total)

## Phase 2 — Deeper access, real weights, development probability

- ✅ **Development Probability Index (RQ4)** — shipped: LODES8 job growth
  2013→2022 + BPS county permit rate/momentum + demand-side trends
  (methodology §7). Remaining upgrade: municipal permits / Section 3A
  district capacity to replace the county broadcast.
- ✅ **Interactive explorer web bundle** — shipped: enriched tract GeoJSON
  (index surfaces, SUIT block scores for client-side re-weighting, HSI domain
  scores, trend/2030 fields), transit lines/stations, optimized sites.
- **GTFS bus networks** (MBTA bus + all RTAs) to fix the rail-only ACCESS
  bias that suppresses Springfield/PVTA-territory suitability
- **Network isochrones** (walk-time service areas) replacing straight-line
  distance bands
- **Statistical weighting:** PCA / regression-informed weights beside the
  AHP-style judgment set, plus a published weight-sensitivity table
  (top-decile stability under ±20% perturbation)
- **Budgeted optimization:** capacity-constrained, multi-scenario MCLP /
  p-median runs replacing the fixed-p demo
- **Interactive web map** (MapLibre, vendored, CSP-safe) from the committed
  GeoJSON, hosted alongside mapzimus.com
- Lint CI, then fixture-cached pipeline CI

## Phase 3 — Scale-out, real models, cost scenarios

- **National county-level pilot** (same pipeline, county geography)
- **Panel pressure model** in the Byrne (2013) / Glynn & Fox (2019)
  tradition: CoC-level rates on housing-market covariates with temporal
  holdout — replacing judgment-weighted HPP with an estimated one
- **Scenario engine:** rent-shock, production-target, and policy scenarios
  over the trend component
- **Cost model for a supportive-housing network** — construction, land,
  operations, staffing vs funding assumptions. The "campus" concept from the
  original project brainstorm is priced here as a clearly-labeled conceptual
  scenario, alongside scattered-site alternatives, so the congregate-vs-
  scattered tension in the evidence (proposal §3.6–3.7) gets a number, not a
  vibe.
- **Population-segment layers:** distinct suitability weightings for single
  adults, families, veterans, recovery, and intensive-support populations

## Phase 4 — Operational depth

- Scenario dashboard; eviction filings (data-use agreement permitting);
  HUD CHAS depth-of-need; flood and heat exposure screens; climate-migration
  sensitivity
