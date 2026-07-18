# Predicting Tomorrow's Housing Crisis: A GIS Suitability Model for Future Public Housing and Homelessness Prevention

**Maxwell Howe** · Research proposal & living methods document · 2026

*Citations marked `[verify]` are pending full bibliographic verification and
must be checked before any formal submission. Unmarked citations in the
References have been verified against their venues.*

---

## 1. Introduction

### 1.1 Background and Significance

Massachusetts is living through the sharpest housing affordability crisis in
its modern history. Median rents in Greater Boston rank among the highest of
any U.S. metro `[verify]`, roughly half of renter households statewide pay
more than 30% of income toward housing, and the state's 2024 Point-in-Time
census counted **29,360 people experiencing homelessness across its eleven
Continuums of Care** — among the highest per-capita figures in the nation and
the driver of an Emergency Assistance family-shelter system that reached its
capacity cap in late 2023 `[verify details]`. Massachusetts remains the only
state with a general right-to-shelter obligation for eligible families, which
converts housing-market failure directly into fiscal and operational strain.

Homelessness is conventionally discussed as an individual-level phenomenon —
addiction, illness, misfortune. Two decades of community-level research
invert that framing: *rates* of homelessness across places are explained
overwhelmingly by housing-market conditions — rent levels, rent growth, and
vacancy — rather than by the prevalence of individual risk factors (Quigley
and Raphael 2001; Byrne et al. 2013; Glynn and Fox 2019; Colburn and Aldern
2022). Where rents rise and vacancies tighten, homelessness follows. That
regularity is what makes the problem *spatial*, and what makes it — within
honest limits — *anticipatable*.

Public and supportive housing investment, meanwhile, is slow and lumpy:
projects take a decade from concept to occupancy. Decisions made today about
*where* to build determine which communities will have capacity when
tomorrow's pressure arrives. Yet siting is routinely driven by parcel
opportunism and political path-of-least-resistance rather than by any
systematic reading of where need is heading and where residents would be
connected to transit, jobs, and services.

This project applies the toolset of GIS-based suitability modeling — the same
multi-criteria tradition used for infrastructure siting — to that gap.

### 1.2 Research Objective

Build an open, reproducible, tract-scale GIS screening model for
Massachusetts that answers four questions:

- **RQ1 — Housing stress:** Which census tracts exhibit the most severe
  current housing stress, and how has it moved over the last decade?
  (*Housing Stress Index*, shipped in v1)
- **RQ2 — Emerging pressure:** Where do the community-level correlates of
  homelessness concentrate and intensify? (*Homelessness Pressure Proxy*,
  shipped in v1)
- **RQ3 — Siting suitability:** Where would new supportive/public housing
  combine high need with high opportunity — transit, jobs, absorptive
  multifamily fabric? (*Supportive-Housing Suitability Index*, shipped in v1,
  with a maximal-coverage site-selection demonstration)
- **RQ4 — Development trajectory:** Where is market-rate growth and
  permitting momentum likely to go? (*Development Probability Index*, Phase 2)

The deliverable is a planning-support instrument, not a prophecy: a
transparent, criticizable screening surface that a housing agency, CDC, or
regional planning body could interrogate, re-weight, and extend.

### 1.3 Structure

Section 2 sets the Massachusetts policy and spatial context. Section 3
reviews the literature this model stands on. Section 4 specifies the
methodology (with full index mathematics in
[methodology.md](methodology.md)). Section 5 concludes.
[data-dictionary.md](data-dictionary.md) documents every dataset;
[roadmap.md](roadmap.md) sequences future phases.

---

## 2. Policy and Spatial Context: The Massachusetts Housing Landscape

### 2.1 Stress, supply, and the shelter system

The state's affordability arithmetic is structural: decades of
under-production against strong knowledge-economy demand. Statewide
production targets on the order of 200,000 additional homes by 2030 have been
articulated by the Executive Office of Housing and Livable Communities
(EOHLC) `[verify figure]`. The 2024 PIT count of 29,360 (11 CoCs; HUD 2024)
and the EA shelter system's 2023–24 capacity crisis `[verify]` are the sharp
end of that arithmetic. Homelessness in Massachusetts is disproportionately
*family* homelessness and disproportionately *sheltered* — a distinct profile
from the West Coast crisis states, and one that makes preventive capacity
planning unusually tractable: the system already touches most of the affected
population.

### 2.2 Policy instruments

The instrument set is broad but fragmented:

- **Chapter 40B** (1969): the comprehensive-permit statute; municipalities
  below 10% subsidized housing inventory face override of local zoning.
- **MBTA Communities Act / Section 3A** (2021): requires ~177 MBTA-served
  municipalities `[verify count]` to zone multifamily districts near transit
  — a direct policy analogue of this model's transit-weighted ACCESS block.
- **Affordable Homes Act** (2024): a multi-billion-dollar housing bond
  authorization `[verify figure]`.
- **Federal:** LIHTC allocation, HUD Continuum-of-Care program funding, and
  public housing capital streams.

What none of these instruments carries is a *forward-looking spatial
targeting layer* — evidence about where pressure is heading, at sub-municipal
resolution, on open data. That is the niche this project occupies.

### 2.3 Equity and Environmental Justice context

Massachusetts codified Environmental Justice population definitions in its
2021 climate law (income, minority share, English isolation), and MassGIS
publishes the qualifying 2020 block groups. Housing siting has its own
charged equity history — exclusionary zoning on one side, and on the other a
record of concentrating subsidized housing in already-disinvested
neighborhoods. This model takes an explicit position (§4.4): need pulls the
index up, but *opportunity access* — transit, jobs, multifamily fabric —
carries 35% of the suitability weight precisely so the surface cannot
recommend warehousing need in isolated places. Race and ethnicity are
excluded from all index inputs and appear only in post-hoc equity validation.

### 2.4 Spatial constraints

The binding constraints are familiar: transit geography (the rapid-transit
network is Boston-radial; 240 commuter-rail stations extend reach; western
regions rely on RTA bus service that v1 cannot yet see), zoning capacity,
buildable land, and infrastructure. The pilot's own outputs surface the
consequence: Springfield-area tracts lead the state on housing stress but
fall out of the suitability top decile on rail-based access — a bias
documented in methodology §6 and corrected by GTFS bus integration in
Phase 2.

---

## 3. Literature Review

### 3.1 Community-level determinants of homelessness

The foundational result: differences in homelessness *rates* across
communities are explained principally by housing-market variables. Quigley
and Raphael (2001) established the economic framing — modest rent increases
in tight markets translate into measurable increases in homelessness. Byrne
et al. (2013) modeled rates across all U.S. CoCs and found rent levels and
housing-market indicators dominant, with local demographic composition
secondary. Glynn and Fox (2019), modeling metro-level dynamics with Zillow
rent data, identified a sharply *nonlinear* response: past roughly the point
where median rent-to-income exceeds ~32%, expected homelessness rises
steeply. Colburn and Aldern (2022) synthesized the cross-city evidence into
the now-standard formulation — per-capita homelessness tracks rents and
vacancies, not local rates of poverty, addiction, or mental illness, which is
why Detroit and West Virginia have low homelessness and Boston, Seattle, and
San Francisco have high homelessness. Hanratty `[verify]` extends the panel
evidence at CoC level.

**Implication for this model:** a defensible tract-level pressure proxy
should be built *from housing-market stress first* (severe rent burden, rent
growth, vacancy tightness), with poverty and vulnerability as secondary
weights — exactly the HPP weighting in methodology §5.

### 3.2 Measuring housing stress

The measurement conventions are stable: cost burden (≥30% of income) and
severe burden (≥50%) from ACS table B25070; overcrowding (>1.0
persons/room, B25014) as the observable trace of doubling-up; rental vacancy
as market slack; HUD's CHAS tabulations for depth-of-need detail `[verify]`.
Composite-index practice (including CDC/ATSDR's SVI, Flanagan et al.
`[verify]`) supplies the percentile-rank normalization discipline this model
adopts.

### 3.3 GIS multi-criteria decision analysis and suitability modeling

GIS-MCDA is the workhorse of siting studies (Malczewski `[verify]`): criteria
are normalized, weighted (AHP being the canonical elicitation method — Saaty
`[verify]`), and combined into a continuous suitability surface. The
tradition is mature in facility and infrastructure siting — including EV
charging placement, where weighted overlays feed formal optimization — and
transfers directly: supportive housing is a facility whose "service" is
stability, and whose siting criteria (need, access, feasibility, equity) are
spatial. This project is a deliberate transfer of that siting methodology
from infrastructure to social infrastructure.

### 3.4 Spatial diagnostics: density estimation and accessibility

Before any optimization, diagnostic layers establish where need and gaps
are: kernel density and hot-spot statistics for clustering, and
distance/service-area analysis for access. v1 implements banded
distance-to-station access (a straight-line simplification, stated openly);
network-based service areas (walk-time isochrones) are the Phase 2 upgrade.

### 3.5 Location-allocation and spatial optimization

The maximal covering location problem (Church and ReVelle 1974 `[verify]`)
and the p-median family formalize "place p facilities to serve the most
need." Modern practice solves these as mixed-integer programs. This model's
Stage 3 implements a compact MCLP over the suitability surface (25 sites,
5 km radius, CBC solver) as a demonstration that the surface is
*decision-ready*, with realistic budgeted variants deferred to Phase 2.

### 3.6 Does supportive housing work?

The intervention being sited is evidence-backed: permanent supportive housing
stabilizes chronically homeless populations (Corinth 2017 provides careful
causal estimates of its impact on homeless counts), Housing First trials show
large retention gains `[verify: Tsemberis et al.]`, and cost-offset studies
(Culhane's New York work `[verify]`) document partial recoupment through
reduced emergency-system utilization. None of this is uncontested — Corinth's
estimates imply meaningful crowd-out — but the direction is clear enough to
make *where to put it* a first-order question.

### 3.7 Equity, concentration, and opportunity

Fair-housing scholarship warns against re-concentrating subsidized housing in
segregated, service-poor areas; opportunity-mapping practice `[verify:
Kirwan Institute tradition]` argues siting should weigh access to transit,
jobs, and schools. The anti-concentration critique is built into this model's
objective function (the 0.35 ACCESS block), not appended as a caveat.

### 3.8 Predictive analytics in homelessness services

A younger literature applies prediction at two scales: individual-level
prevention targeting (e.g., Los Angeles County's prevention unit `[verify]`)
and community-level early warning. Individual-level prediction raises acute
surveillance and consent concerns; this project deliberately stays at the
aggregate scale, where the analogous risks (stigmatizing places, ecological
inference) are real but manageable through framing and disclosure (§4.6).

### 3.9 Gaps this project addresses

1. **Scale:** the determinants literature stops at CoC/metro level; planning
   happens at parcel/neighborhood level. A tract-scale screening layer
   bridges the two.
2. **Integration:** stress measurement, homelessness-pressure correlates, and
   *siting* suitability live in separate literatures; no open Massachusetts
   tool joins them in one pipeline.
3. **Reproducibility:** siting studies are overwhelmingly one-off and
   closed-source; this pipeline is fully open, re-runnable from public data,
   and re-weightable in config.
4. **Trajectory:** static suitability maps ignore where stress is *heading*;
   the trend component (decade deltas, screening extrapolation) makes
   direction a first-class input.

---

## 4. Methodology

### 4.1 Four-stage workflow

Mirroring the GIS siting tradition (and the author's prior EV-infrastructure
siting framework), the model runs four stages:

| Stage | Function | v1 implementation |
|---|---|---|
| 1. Spatial diagnostics | Where is need and access today? | ACS indicator surfaces; banded transit distance (straight-line, stated); SVI/EJ overlays |
| 2. Suitability mapping | Weighted multi-criteria composite | HSI · HPP · SUIT percentile indices (methodology §§3–6) |
| 3. Spatial optimization | Decision-ready site selection | Maximal-coverage MCLP demo (PuLP/CBC, p=25, 5 km) |
| 4. Equity validation | Who benefits? | EJ-share and income/renter overlays on outputs; race used here only |

The pipeline is nine numbered Python scripts (`pipeline/01…99`), one stage
per script, each idempotent, orchestrated by `make all`.

### 4.2 Data

Nine public layers power v1 — ACS 5-year (2019–2023 and 2009–2013),
cartographic tract/county boundaries, the 2010→2020 tract relationship file,
HUD PIT counts (validation only), CDC SVI 2022, and MassGIS rapid transit,
commuter rail, and 2020 EJ polygons. Full provenance, URLs, licenses, and
access gotchas: [data-dictionary.md](data-dictionary.md).

### 4.3 Tools

Pure open-source Python: geopandas/shapely/pyproj for spatial operations,
pandas/pyarrow for tabular work, mapclassify + matplotlib for classed
cartography, PuLP/CBC for optimization. No proprietary GIS is required;
every step has a QGIS equivalent (weighted overlay via Raster Calculator,
service areas via the network plugins) for practitioners who prefer the
desktop route. Projection: EPSG:26986 throughout the analysis.

### 4.4 Criteria and weights

Full mathematics in [methodology.md](methodology.md). In summary: indicators
are direction-aligned and percentile-normalized statewide; HSI weights cost
burden 0.40, availability 0.25, trajectory 0.20, precarity 0.15; HPP weights
severe burden 0.30, poverty 0.20, overcrowding 0.15, rent trend 0.15, SVI
socioeconomic 0.10, market tightness 0.10; SUIT combines need 0.45, access
0.35, vulnerability 0.20. Weights are AHP-style judgments stated as such,
config-editable, with statistical re-estimation and sensitivity analysis
scheduled in Phase 2.

### 4.5 Implementation plan

- **Phase 1 (this repository, complete):** statewide MA pilot — data
  pipeline, three indices, five publication maps, optimization demo,
  validation battery.
- **Phase 2:** Development Probability Index (permits + LODES); GTFS bus
  access; network isochrones; budgeted optimization scenarios; PCA/regression
  weighting + sensitivity; interactive web map.
- **Phase 3:** national county-level scale-out; panel-regression pressure
  model with temporal holdout; scenario engine; cost modeling for a
  supportive-housing network — including the "campus" concept below.
- **Phase 4:** dashboard, evictions, CHAS depth-of-need, climate layers.

*On the "public housing campus" concept:* the long-horizon idea that
motivated this project — standardized supportive campuses combining private
units, family housing, shared services, meal provision, and on-site
employment pathways — is retained **as a clearly-labeled conceptual scenario
for Phase 3 cost modeling**, not as a recommendation of this analysis. Its
congregate form sits in tension with the scattered-site, opportunity-access
evidence reviewed in §3.6–3.7; if the cost model is built, that tension is
part of what it must price.

### 4.6 Limitations, ethics, and equity commitments

**Ecological inference.** Every output describes tracts, never people. A
high-pressure tract implies nothing about any resident. The model must never
be used to target, screen, or profile individuals — and it structurally
cannot, containing no individual-level data.

**Proxy honesty.** No tract-level homelessness measure exists; the HPP is a
correlate composite and says so on its own map face. PIT ground truth is
CoC-level, single-night, and undercounts the doubled-up.

**Aggregation choices.** MAUP applies; the tract is named on every output.
Small-population tracts are masked to an explicit no-data class, never
silently dropped.

**Anti-stigmatization.** Screening language ("pressure," "priority") is used
everywhere; maps carry the caption "not a prediction about individuals."
Publishing a "homelessness risk" label onto named neighborhoods has real
costs (insurance, lending, reputation); the proxy framing, percentile scaling
(relative, not absolute), and disclosure lines are the mitigations, and
community review belongs ahead of any operational use.

**Concentration vs. exclusion.** The access weighting resists dumping need
into isolated places; conversely a pure-opportunity index would steer all
investment to expensive transit-rich areas. The 45/35/20 balance is a stated
value judgment, exposed in config for others to contest.

**Race.** Excluded from every index input; used only to validate that
outputs would not distribute benefit inequitably.

**Prediction humility.** The trend component is persistence extrapolation; it
cannot see policy shocks (MBTA Communities buildout, shelter policy changes,
rate shifts). That is why outputs are screening surfaces for human
deliberation, not rankings for automatic execution — and why community
engagement outranks model output in any real siting process.

---

## 5. Conclusion

This proposal reframes a moral emergency as, in part, a tractable spatial
planning problem: homelessness pressure follows housing-market stress, stress
is measurable and trending, and the supply response is slow enough that
knowing *where* a decade early is genuinely valuable. The pilot demonstrates
the full arc — open data to stress index to pressure proxy to suitability
surface to a decision-ready site-selection demo — on 1,613 Massachusetts
tracts, with every weight exposed, every limitation stated, and every claim
sized to what a screening model can honestly support. The phases ahead
(development probability, bus-inclusive access, statistical weighting,
national scale-out, cost scenarios) each remove a stated limitation without
changing the contract: places, not people; screening, not prophecy; evidence
for deliberation, not a substitute for it.

---

## References

*Verified:*

Byrne, Thomas, Ellen A. Munley, Jamison D. Fargo, Ann E. Montgomery, and
Dennis P. Culhane. 2013. "New Perspectives on Community-Level Determinants of
Homelessness." *Journal of Urban Affairs* 35 (5): 607–625.

Colburn, Gregg, and Clayton Page Aldern. 2022. *Homelessness Is a Housing
Problem: How Structural Factors Explain U.S. Patterns*. Oakland: University
of California Press.

Corinth, Kevin. 2017. "The Impact of Permanent Supportive Housing on Homeless
Populations." *Journal of Housing Economics* 35: 69–84.

Glynn, Chris, and Emily B. Fox. 2019. "Dynamics of Homelessness in Urban
America." *Annals of Applied Statistics* 13 (1): 573–605.

Quigley, John M., and Steven Raphael. 2001. "The Economics of Homelessness:
The Evidence from North America." *European Journal of Housing Policy* 1 (3):
323–336.

U.S. Department of Housing and Urban Development. 2024. *2007–2024
Point-in-Time Estimates by CoC* (data file, huduser.gov); 2024 AHAR Part 1.

*Pending verification `[verify]`:*

Church, Richard, and Charles ReVelle. 1974. "The Maximal Covering Location
Problem." *Papers of the Regional Science Association* 32: 101–118. `[verify]`

Culhane, Dennis P., Stephen Metraux, and Trevor Hadley. 2002. "Public Service
Reductions Associated with Placement of Homeless Persons with Severe Mental
Illness in Supportive Housing." *Housing Policy Debate* 13 (1). `[verify]`

Flanagan, Barry E., et al. 2011. "A Social Vulnerability Index for Disaster
Management." *Journal of Homeland Security and Emergency Management* 8 (1).
`[verify]`

Hanratty, Maria. 2017. "Do Local Economic Conditions Affect Homelessness?"
*Housing Policy Debate* 27 (4). `[verify]`

Malczewski, Jacek. 2006. "GIS-Based Multicriteria Decision Analysis: A Survey
of the Literature." *IJGIS* 20 (7): 703–726. `[verify]`

Saaty, Thomas L. 1980. *The Analytic Hierarchy Process*. New York:
McGraw-Hill. `[verify]`

Tsemberis, Sam, Leyla Gulcur, and Maria Nakae. 2004. "Housing First, Consumer
Choice, and Harm Reduction for Homeless Individuals with a Dual Diagnosis."
*American Journal of Public Health* 94 (4): 651–656. `[verify]`

Massachusetts policy documents (EOHLC production plans, Affordable Homes Act
2024, MBTA Communities / Section 3A guidance, EA shelter system reports).
`[verify all figures before formal use]`
