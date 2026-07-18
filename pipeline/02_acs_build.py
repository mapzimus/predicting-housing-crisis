"""Stage 02 — pull ACS 5-year tract tables for both vintages and derive rates.

Needs CENSUS_API_KEY (free: https://api.census.gov/data/key_signup.html) in the
environment or in .env. Without one this stage records a skip marker and exits
0 so `make all` still completes in degraded (SVI-only) mode.

Outputs: data/processed/acs_tracts_2023.parquet (2020-vintage GEOIDs) and
acs_tracts_2013.parquet (2010-vintage GEOIDs), plus a tiny state-level
cross-check table used by 99_validate.
"""

import json

import pandas as pd
import requests

from _util import (
    ACS_SKIPPED_MARKER,
    BROWSER_UA,
    PROCESSED,
    RAW,
    census_api_key,
    die,
    ensure_geoid,
    load_config,
    log,
    null_acs_sentinels,
)

SESSION = requests.Session()
SESSION.headers["User-Agent"] = BROWSER_UA


def api_get(url: str, cache: str) -> list[list]:
    """GET a Census API URL with a raw-JSON cache for offline re-runs."""
    cache_path = RAW / "acs" / cache
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if cache_path.exists():
        log(f"cached  {cache}")
        return json.loads(cache_path.read_text())
    r = SESSION.get(url, timeout=120)
    if r.status_code != 200:
        die(f"Census API {r.status_code} for {url.split('&key=')[0]}: {r.text[:300]}")
    data = r.json()
    cache_path.write_text(json.dumps(data))
    log(f"fetched {cache} ({len(data) - 1} rows)")
    return data


def preflight(base: str, year: int, dataset: str, codes: list[str]) -> None:
    """Assert every requested variable exists in this vintage before querying."""
    url = f"{base}/{year}/{dataset}/variables.json"
    known = api_get(url, f"variables_{year}.json")["variables"]  # type: ignore[call-overload]
    missing = [c for c in codes if c not in known]
    if missing:
        die(f"variables missing from {year} {dataset}: {missing}")


def rows_to_frame(data: list[list], rename: dict[str, str]) -> pd.DataFrame:
    df = pd.DataFrame(data[1:], columns=data[0]).rename(columns=rename)
    for col in rename.values():
        df[col] = null_acs_sentinels(df[col])
    return df


def derive_rates(df: pd.DataFrame) -> pd.DataFrame:
    """Shared derived indicators, computed identically for both vintages."""
    rb_computed = df["rb_universe"] - df["rb_not_computed"]
    df["pct_rent_burden30"] = (
        df[["rb_30_34", "rb_35_39", "rb_40_49", "rb_50_plus"]].sum(axis=1) / rb_computed
    )
    df["pct_rent_burden50"] = df["rb_50_plus"] / rb_computed
    df["rent_to_income"] = df["median_gross_rent"] / (df["median_hh_income"] / 12.0)
    df["rental_vacancy"] = df["vacant_for_rent"] / (
        df["vacant_for_rent"] + df["renter_occupied"]
    )
    crowd = [
        "own_crowd_101_150", "own_crowd_151_200", "own_crowd_201_plus",
        "rent_crowd_101_150", "rent_crowd_151_200", "rent_crowd_201_plus",
    ]
    df["pct_overcrowded"] = df[crowd].sum(axis=1) / df["opr_universe"]
    df["pct_poverty"] = df["below_poverty"] / df["poverty_universe"]
    df["pct_unemployed"] = df["unemployed"] / df["civ_labor_force"]
    df["employment_rate"] = df["employed"] / df["civ_labor_force"]
    df["pct_multifamily5"] = (
        df[["units_5_9", "units_10_19", "units_20_49", "units_50_plus"]].sum(axis=1)
        / df["structures_universe"]
    )
    df["pct_renter"] = df["renter_occupied"] / df["tenure_total"]
    df["group_quarters_share"] = df["group_quarters_pop"] / df["total_pop"]
    return df


def pull_vintage(cfg: dict, vintage: dict, key: str) -> pd.DataFrame:
    base, codes = cfg["acs"]["base_url"], list(cfg["acs"]["variables"])
    rename = dict(cfg["acs"]["variables"])
    year, dataset = vintage["year"], vintage["dataset"]
    state = cfg["study_area"]["state_fips"]
    preflight(base, year, dataset, codes)
    get = "NAME," + ",".join(codes)

    if vintage["geoid_vintage"] == 2020:
        # Single statewide call (modern vintages accept in=state alone).
        url = f"{base}/{year}/{dataset}?get={get}&for=tract:*&in=state:{state}&key={key}"
        frames = [rows_to_frame(api_get(url, f"acs5_{year}_tracts.json"), rename)]
    else:
        # Older vintages require the full parent chain — loop the 14 counties.
        frames = []
        for county in cfg["study_area"]["county_fips"]:
            url = (
                f"{base}/{year}/{dataset}?get={get}"
                f"&for=tract:*&in=state:{state}%20county:{county}&key={key}"
            )
            frames.append(
                rows_to_frame(api_get(url, f"acs5_{year}_tracts_{county}.json"), rename)
            )

    df = pd.concat(frames, ignore_index=True)
    df["GEOID"] = df["state"] + df["county"] + df["tract"]
    df = ensure_geoid(df, "GEOID", 11)
    if df["GEOID"].duplicated().any():
        die(f"duplicate GEOIDs in {year} pull")
    df = derive_rates(df)
    log(f"{year} ACS: {len(df)} tracts")
    return df.drop(columns=["state", "county", "tract"])


def pull_state_checks(cfg: dict, key: str) -> pd.DataFrame:
    """State-level medians for the ±10% aggregation cross-check in 99."""
    base = cfg["acs"]["base_url"]
    year = cfg["acs"]["current"]["year"]
    state = cfg["study_area"]["state_fips"]
    url = (
        f"{base}/{year}/{cfg['acs']['current']['dataset']}"
        f"?get=B19013_001E,B25064_001E&for=state:{state}&key={key}"
    )
    data = api_get(url, f"acs5_{year}_state_check.json")
    df = pd.DataFrame(data[1:], columns=data[0])
    for col in ("B19013_001E", "B25064_001E"):
        df[col] = null_acs_sentinels(df[col])
    return df.rename(
        columns={"B19013_001E": "state_median_hh_income", "B25064_001E": "state_median_gross_rent"}
    )


def main() -> None:
    cfg = load_config("variables.yml")
    key = census_api_key()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    if not key:
        ACS_SKIPPED_MARKER.write_text(
            "02_acs_build ran without CENSUS_API_KEY; pipeline is in degraded mode.\n"
        )
        log("WARNING: no CENSUS_API_KEY found (.env or environment).")
        log("WARNING: skipping ACS pull — indices will fall back to CDC SVI fields.")
        log("Sign up (free, instant): https://api.census.gov/data/key_signup.html")
        return

    current = pull_vintage(cfg, cfg["acs"]["current"], key)
    baseline = pull_vintage(cfg, cfg["acs"]["baseline"], key)
    checks = pull_state_checks(cfg, key)

    current.to_parquet(PROCESSED / "acs_tracts_2023.parquet", index=False)
    baseline.to_parquet(PROCESSED / "acs_tracts_2013.parquet", index=False)
    checks.to_parquet(PROCESSED / "acs_state_checks.parquet", index=False)
    ACS_SKIPPED_MARKER.unlink(missing_ok=True)

    exp = cfg["study_area"]["expected_tracts_2020"]
    if not exp - 20 <= len(current) <= exp + 40:
        die(f"2023 tract count {len(current)} far from expected {exp}")
    log("stage 02 complete — full (keyed) mode")


if __name__ == "__main__":
    main()
