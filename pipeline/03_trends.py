"""Stage 03 — put 2013 baselines onto 2020 tract geometry and compute deltas.

Tract lines were redrawn for 2020, so 2013 values (2010-vintage GEOIDs) are
apportioned onto 2020 tracts with the official Census relationship file:
1:1 and split tracts inherit their single 2010 parent's value; merged tracts
get a land-area-weighted mean (an approximation for medians, documented in
docs/methodology.md). Skips cleanly when 02 ran in degraded mode.

Output: data/processed/trends_2020tracts.parquet
"""

import pandas as pd

from _util import ACS_SKIPPED_MARKER, PROCESSED, RAW, ensure_geoid, load_config, log

# Indicators carried across the crosswalk. Dollar-valued ones get deflated.
RATE_COLS = [
    "pct_rent_burden30", "pct_rent_burden50", "pct_poverty",
    "rental_vacancy", "pct_overcrowded",
]
DOLLAR_COLS = ["median_gross_rent", "median_home_value", "median_hh_income"]
COUNT_COLS = ["total_pop"]


def main() -> None:
    acs23 = PROCESSED / "acs_tracts_2023.parquet"
    acs13 = PROCESSED / "acs_tracts_2013.parquet"
    if ACS_SKIPPED_MARKER.exists() or not (acs23.exists() and acs13.exists()):
        log("stage 03 skipped — no ACS tables (degraded mode)")
        return

    weights_cfg = load_config("weights.yml")["trend"]
    deflate = weights_cfg["cpi_deflator_2013_to_2023"]
    factor = weights_cfg["extrapolation_factor"]

    current = pd.read_parquet(acs23)
    baseline = pd.read_parquet(acs13)

    rel = pd.read_csv(
        RAW / load_config("variables.yml")["sources"]["tract_rel"]["dest"],
        sep="|", dtype=str,
    )
    rel = ensure_geoid(rel, "GEOID_TRACT_20", 11)
    rel = ensure_geoid(rel, "GEOID_TRACT_10", 11)
    rel["AREALAND_PART"] = pd.to_numeric(rel["AREALAND_PART"])

    # Weight each 2010 contributor by its share of the 2020 tract's land.
    rel["w"] = rel["AREALAND_PART"] / rel.groupby("GEOID_TRACT_20")[
        "AREALAND_PART"
    ].transform("sum")
    rel = rel.dropna(subset=["w"])

    n_parents = rel.groupby("GEOID_TRACT_20")["GEOID_TRACT_10"].nunique()
    log(
        f"crosswalk: {len(n_parents)} 2020 tracts — "
        f"{(n_parents == 1).sum()} single-parent, {(n_parents > 1).sum()} merged"
    )

    cols = RATE_COLS + DOLLAR_COLS + COUNT_COLS
    merged = rel.merge(
        baseline[["GEOID"] + cols], left_on="GEOID_TRACT_10", right_on="GEOID",
        how="left",
    )
    for col in cols:
        merged[f"wx_{col}"] = merged[col] * merged["w"]
        merged[f"wm_{col}"] = merged["w"] * merged[col].notna()
    agg = merged.groupby("GEOID_TRACT_20")[
        [f"wx_{c}" for c in cols] + [f"wm_{c}" for c in cols]
    ].sum(min_count=1)
    out = pd.DataFrame(index=agg.index)
    for col in cols:
        # Renormalize by the weight that actually had data, so a single NaN
        # parent doesn't drag the mean toward zero.
        out[f"base_{col}"] = agg[f"wx_{col}"] / agg[f"wm_{col}"]
    out = out.reset_index().rename(columns={"GEOID_TRACT_20": "GEOID"})

    out = current[["GEOID"] + cols].merge(out, on="GEOID", how="left")
    for col in DOLLAR_COLS:
        out[f"base_{col}_real"] = out[f"base_{col}"] * deflate

    # Deltas: percentage-point for rates, 2023 dollars for dollar columns.
    out["d_rent_burden30"] = out["pct_rent_burden30"] - out["base_pct_rent_burden30"]
    out["d_rent_burden50"] = out["pct_rent_burden50"] - out["base_pct_rent_burden50"]
    out["d_poverty"] = out["pct_poverty"] - out["base_pct_poverty"]
    out["d_real_rent"] = out["median_gross_rent"] - out["base_median_gross_rent_real"]
    out["d_real_value"] = out["median_home_value"] - out["base_median_home_value_real"]
    out["d_pop_pct"] = (out["total_pop"] - out["base_total_pop"]) / out["base_total_pop"]

    # Screening extrapolation to ~2030 (documented as such, not a forecast).
    out["proj2030_rent_burden30"] = (
        out["pct_rent_burden30"] + factor * out["d_rent_burden30"]
    ).clip(0, 1)
    out["proj2030_real_rent"] = out["median_gross_rent"] + factor * out["d_real_rent"]

    keep = ["GEOID"] + [c for c in out.columns if c.startswith(("base_", "d_", "proj2030_"))]
    out[keep].to_parquet(PROCESSED / "trends_2020tracts.parquet", index=False)

    populated = current.loc[current["total_pop"] > 0, "GEOID"]
    coverage = out.set_index("GEOID").loc[
        out["GEOID"].isin(populated), "base_pct_rent_burden30"
    ].notna().mean()
    log(f"baseline coverage of populated 2020 tracts: {coverage:.1%}")
    if coverage < 0.97:
        log("WARNING: crosswalk coverage below 97% — inspect before trusting trends")
    log("stage 03 complete")


if __name__ == "__main__":
    main()
