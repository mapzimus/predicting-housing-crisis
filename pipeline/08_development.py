"""Stage 08 — development-pressure inputs for the Development Probability Index.

Two sources, both fetched by stage 01:
- LEHD LODES8 Workplace Area Characteristics (WAC): total jobs per 2020 census
  block, aggregated to tracts, 2013 vs 2022 -> tract job growth. LODES8
  publishes every year on 2020 geography, so no crosswalk is needed.
- Census Building Permits Survey (county annual): permitted housing units,
  2013 vs 2023, normalized per 1,000 existing units (ACS B25002) and broadcast
  county->tract. That broadcast is an ecological simplification, stated in
  docs/methodology.md; tract-level permits data does not exist publicly.

Runs after 02 (needs ACS units/household counts); output feeds 05.
Output: data/processed/development.parquet
"""

import gzip

import pandas as pd

from _util import PROCESSED, RAW, die, ensure_geoid, load_config, log


def load_lodes(path, state_fips: str) -> pd.Series:
    with gzip.open(path, "rt") as f:
        df = pd.read_csv(f, dtype={"w_geocode": str}, usecols=["w_geocode", "C000"])
    df = df[df["w_geocode"].str.startswith(state_fips)]
    tract = df["w_geocode"].str[:11]
    jobs = df.groupby(tract)["C000"].sum()
    log(f"{path.name}: {len(df):,} blocks -> {len(jobs):,} tracts, {jobs.sum():,.0f} jobs")
    return jobs


def load_bps(path, state_fips: str) -> pd.DataFrame:
    """Parse a BPS county annual file (two stacked header rows, then CSV)."""
    with open(path, encoding="latin-1") as f:
        lines = f.read().splitlines()
    head1, head2 = lines[0].split(","), lines[1].split(",")
    names = []
    carry = ""
    for a, b in zip(head1, head2):
        a, b = a.strip(), b.strip()
        if a:
            carry = a
        names.append(f"{carry} {b}".strip() if b else carry)
    rows = [line.split(",") for line in lines[2:] if line.strip()]
    width = max(len(r) for r in rows)
    names = (names + [f"col{i}" for i in range(len(names), width)])[:width]
    df = pd.DataFrame([r + [""] * (width - len(r)) for r in rows], columns=names)
    state_col = next(c for c in df.columns if c.lower() == "fips state")
    county_col = next(c for c in df.columns if c.lower() == "fips county")
    unit_cols = [c for c in df.columns if c.endswith("Units") and "rep" not in c.lower()]
    if len(unit_cols) < 4:
        die(f"BPS parse: expected 4 unit columns, got {unit_cols} in {path.name}")
    df = df[df[state_col].str.strip() == state_fips].copy()
    for c in unit_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    out = pd.DataFrame({
        "county": df[county_col].str.strip().str.zfill(3),
        "units_permitted": df[unit_cols].sum(axis=1),
    }).groupby("county", as_index=False).sum()
    log(f"{path.name}: {len(out)} MA counties, {out['units_permitted'].sum():,.0f} permitted units")
    return out


def main() -> None:
    cfg = load_config("variables.yml")
    state = cfg["study_area"]["state_fips"]
    src = {k: RAW / v["dest"] for k, v in cfg["sources"].items()}

    acs_path = PROCESSED / "acs_tracts_2023.parquet"
    if not acs_path.exists():
        log("stage 08 skipped — no ACS tables (degraded mode has no DPI)")
        return
    acs = pd.read_parquet(acs_path)
    acs = ensure_geoid(acs, "GEOID", 11)

    jobs22 = load_lodes(src["lodes_wac_2022"], state)
    jobs13 = load_lodes(src["lodes_wac_2013"], state)
    dev = acs[["GEOID"]].set_index("GEOID")
    dev["jobs_2022"] = jobs22
    dev["jobs_2013"] = jobs13
    # Growth vs a floor denominator so near-empty tracts don't explode.
    dev["d_jobs_pct"] = (dev["jobs_2022"].fillna(0) - dev["jobs_2013"].fillna(0)) / (
        dev["jobs_2013"].fillna(0).clip(lower=50)
    )

    bps23 = load_bps(src["bps_2023"], state).set_index("county")["units_permitted"]
    bps13 = load_bps(src["bps_2013"], state).set_index("county")["units_permitted"]
    county_units = (
        acs.assign(county=acs["GEOID"].str[2:5])
        .groupby("county")["units_total"].sum()
    )
    rate23 = bps23 / county_units * 1000
    rate13 = bps13 / county_units * 1000
    county = dev.index.str[2:5]
    dev["county_permit_rate"] = rate23.reindex(county).to_numpy()
    dev["county_permit_momentum"] = (rate23 - rate13).reindex(county).to_numpy()

    dev.reset_index().to_parquet(PROCESSED / "development.parquet", index=False)
    cov = dev["jobs_2022"].notna().mean()
    log(f"LODES tract coverage: {cov:.1%}")
    top = dev.nlargest(5, "d_jobs_pct").index.tolist()
    log(f"top job-growth tracts: {top}")
    log("stage 08 complete")


if __name__ == "__main__":
    main()
