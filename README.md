# Predicting Tomorrow's Housing Crisis

**A GIS suitability model for future public housing and homelessness
prevention — Massachusetts census-tract pilot, built entirely on open data
and open-source Python.**

![Supportive-Housing Suitability Index](outputs/maps/suitability_index_web.png)

## What this is

Homelessness rates across communities track housing-market conditions —
rents, rent growth, vacancy — more than anything else about the people who
live there (Byrne et al. 2013; Glynn & Fox 2019; Colburn & Aldern 2022).
That makes housing pressure *spatial*, measurable, and — within honest
limits — anticipatable. This project turns that result into a working
screening model: nine public datasets in, three composite indices out, on
1,613 Massachusetts census tracts.

| Model output | Question it answers | Status |
|---|---|---|
| **Housing Stress Index (HSI)** | Where is housing stress most severe, and how has it moved since 2013? | ✅ v1 |
| **Homelessness Pressure Proxy (HPP)** | Where do the community-level correlates of homelessness stack up? | ✅ v1 |
| **Supportive-Housing Suitability (SUIT)** | Where would new supportive/public housing combine high need with high opportunity? | ✅ v1 (+ site-selection demo) |
| **Development Probability (DPI)** | Where is market growth and permitting momentum heading? | ✅ v1.5 (LODES job growth + BPS permits + demand trends) |

> **What this model is — and is not.** It is a *screening* model over
> aggregate tract-level indicators: a transparent, re-weightable surface for
> human deliberation. It is **not** causal forecasting, it contains **no
> individual-level data**, and it must never be used to target or profile
> people. No tract-level homelessness measure exists, so the pressure layer
> is a labeled *proxy* of literature-based correlates — that disclosure is
> printed on the map itself. Full ethics discussion:
> [docs/proposal.md §4.6](docs/proposal.md).

## Results gallery

| Map | Read |
|---|---|
| [Housing Stress Index](outputs/maps/housing_stress_index.png) | Cost burden + availability + trajectory + precarity, percentile-scored statewide |
| [Suitability Index](outputs/maps/suitability_index.png) | Need (45%) + opportunity access (35%) + vulnerability (20%) |
| [Homelessness Pressure — proxy](outputs/maps/homelessness_pressure_proxy.png) | Correlate composite; **not observed homelessness** (PIT exists only at CoC level) |
| [Development Probability](outputs/maps/development_probability.png) | LODES job growth · county permit momentum · demand-side trends |
| [Rent-burden trend 2013→2023](outputs/maps/trend_rent_burden.png) | Diverging, centered on zero; red = worsening *(full mode)* |
| [Priority tracts](outputs/maps/priority_tracts.png) | Top-decile suitability over the MBTA rapid-transit + commuter-rail network |
| [Optimized sites](outputs/maps/optimized_sites.png) | Maximal-coverage demo: 25 sites, 5 km radius (`make optimize`) |

Pilot face validity: top stress tracts land in Lawrence, Springfield,
Worcester, and Boston's highest-burden neighborhoods; top suitability
concentrates where need meets the transit network. The 2024 HUD PIT
reconciliation (29,360 across 11 MA CoCs) matches the published statewide
figure.

## Method in one paragraph

Four stages, mirroring the GIS siting tradition: **(1) spatial diagnostics**
— ACS indicator surfaces, banded transit access, SVI/EJ overlays; **(2)
suitability mapping** — direction-aligned statewide percentile normalization,
weighted multi-criteria composites (weights in `config/weights.yml`, stated
as AHP-style judgments); **(3) spatial optimization** — a maximal-coverage
MCLP demo (PuLP/CBC) proving the surface is decision-ready; **(4) equity
validation** — EJ/income/renter overlays, with race excluded from all index
inputs by design. A 2010→2020 crosswalk puts decade trends on current tract
lines; dollar deltas are CPI-adjusted; a labeled persistence extrapolation
screens toward ~2030. Full math: [docs/methodology.md](docs/methodology.md).

```
ACS 2019–23 ─┐                                     ┌─ Housing Stress Index
ACS 2009–13 ─┤  01 download    05 indices          ├─ Homelessness Pressure (proxy)
SVI 2022    ─┤  02 acs_build   06 maps    ──────►  ├─ Suitability Index
MassGIS ×3  ─┤  03 trends      07 optimize (opt.)  ├─ Development Probability
LODES ×2    ─┤  04 access      08 development      ├─ 6 choropleths + tables
BPS permits ─┤  99 validate                        ├─ MCLP site demo
HUD PIT     ─┘                                     └─ web bundle (tracts + transit + sites GeoJSON)
```

The web bundle powers the interactive tract explorer at
[mapzimus.com/lab/housing-crisis](https://mapzimus.com/lab/housing-crisis/) —
six switchable surfaces, transit/site overlays, and live re-weighting of the
suitability index in the browser.

## Quickstart

```bash
git clone https://github.com/mapzimus/predicting-housing-crisis
cd predicting-housing-crisis
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # paste your free key: api.census.gov/data/key_signup.html
make all               # download → acs → trends → access → indices → maps → validate
make optimize          # optional: the maximal-coverage site demo
```

- **No API key?** `make all` still completes in a clearly-labeled *degraded
  mode* built from CDC SVI's ACS-derived fields (no trend layer).
- **No network?** Steps 03–06 re-run from the committed
  `data/processed/` artifacts.
- Runtime: ~10 minutes cold, <1 minute warm (all downloads cached).

## Repo tour

| Path | What |
|---|---|
| `pipeline/01…07, 99` | numbered stages; each idempotent, each runnable alone |
| `config/variables.yml` | every ACS code and source URL (rot fixes are one-liners) |
| `config/weights.yml` | all weights, bands, normalization — the experiment surface |
| `data/processed/` | committed parquet/GeoJSON so reviewers can skip the pulls |
| `outputs/maps/`, `outputs/tables/` | committed results |
| `docs/proposal.md` | research proposal: context, literature, methodology, ethics |
| `docs/methodology.md` | the index math, in full |
| `docs/data-dictionary.md` | per-dataset provenance, terms, and gotchas |
| `docs/roadmap.md` | Phases 2–4 |

## Data sources

U.S. Census Bureau (ACS 5-year 2019–2023 & 2009–2013, cartographic
boundaries, tract relationship files, Building Permits Survey) · U.S. Census
Bureau LEHD (LODES8 workplace jobs 2013 & 2022) · HUD (PIT counts 2007–2024,
validation only) · CDC/ATSDR (Social Vulnerability Index 2022) · MassGIS
(MBTA rapid transit, trains, 2020 Environmental Justice populations — Bureau
of Geographic Information, Commonwealth of Massachusetts). Details and terms:
[docs/data-dictionary.md](docs/data-dictionary.md).

## Author

**Maxwell Howe** — GIS professional; Salem, MA.
Portfolio: [maxwellhowegis.com](https://maxwellhowegis.com) · Lab:
[mapzimus.com](https://mapzimus.com) · Contact: mhowe.gis@gmail.com

Code is MIT-licensed; datasets remain under their providers' terms.
