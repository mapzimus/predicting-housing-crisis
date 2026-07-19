"""Stage 05 — compute the three composite indices per 2020 tract.

- Housing Stress Index (HSI): weighted domains of cost burden, availability,
  trajectory, and precarity.
- Homelessness Pressure Proxy (HPP): literature-based correlate composite —
  NOT observed homelessness (PIT counts exist only at CoC level).
- Supportive-Housing Suitability (SUIT): need + opportunity access +
  vulnerability; access is the anti-concentration safeguard.

Each indicator is direction-aligned to "higher = more stress/priority" and
normalized statewide (percentile by default). Designed scores that are already
0-100 or 0-1 (transit bands, SVI ranks, EJ share) are used on their native
scale instead of being re-ranked, so their intentional spacing survives.

Runs in full mode when stage 02 produced ACS tables, otherwise falls back to a
degraded composite built from CDC SVI's ACS-derived EP_* fields (no trend
domain). The mode is recorded in data/processed/run_meta.json and echoed on
every map.

Outputs: ma_tract_indices.parquet / .geojson / .csv, top_decile_suitability.csv
"""

import json
import time

import geopandas as gpd
import pandas as pd

from _util import (
    ACS_SKIPPED_MARKER,
    PROCESSED,
    RAW,
    TABLES,
    die,
    ensure_geoid,
    load_config,
    log,
    normalize,
)

# member name in weights.yml -> (source column, transform)
# transforms: rank (percentile, higher=worse), rank_inv (percentile, inverted),
# scale100 (0-1 value * 100 used as-is), raw (already 0-100).
FULL_SPEC = {
    "pct_rent_burden30": ("pct_rent_burden30", "rank"),
    "pct_rent_burden50": ("pct_rent_burden50", "rank"),
    "rent_to_income": ("rent_to_income", "rank"),
    "rental_vacancy_inv": ("rental_vacancy", "rank_inv"),
    "pct_overcrowded": ("pct_overcrowded", "rank"),
    "d_rent_burden30": ("d_rent_burden30", "rank"),
    "d_real_rent": ("d_real_rent", "rank"),
    "d_real_value": ("d_real_value", "rank"),
    "pct_poverty": ("pct_poverty", "rank"),
    "pct_unemployed": ("pct_unemployed", "rank"),
    "svi_socioeconomic": ("svi_socioeconomic", "scale100"),
    "hsi": ("HSI", "raw"),
    "hpp": ("HPP", "raw"),
    "transit_score": ("transit_score", "raw"),
    "pct_multifamily5": ("pct_multifamily5", "rank"),
    "employment_rate": ("employment_rate", "rank"),
    "svi_overall": ("svi_overall", "scale100"),
    "ej_share": ("ej_share", "scale100"),
    # Development Probability Index members (stage 08)
    "d_jobs_pct": ("d_jobs_pct", "rank"),
    "county_permit_rate": ("county_permit_rate", "rank"),
    "county_permit_momentum": ("county_permit_momentum", "rank"),
    "d_pop_pct": ("d_pop_pct", "rank"),
}

# Substitutions when the ACS layer is absent (SVI EP_* fields are 0-100 percents).
DEGRADED_SUBS = {
    "pct_rent_burden30": ("ep_cost_burden", "rank"),
    "pct_rent_burden50": ("ep_cost_burden", "rank"),
    "rent_to_income": None,
    "rental_vacancy_inv": None,
    "pct_overcrowded": ("ep_overcrowded", "rank"),
    "d_rent_burden30": None,
    "d_real_rent": None,
    "d_real_value": None,
    "pct_poverty": ("ep_poverty150", "rank"),
    "pct_unemployed": ("ep_unemployed", "rank"),
    "pct_multifamily5": ("ep_multiunit", "rank"),
    "employment_rate": ("ep_unemployed", "rank_inv"),
}


def member_score(df: pd.DataFrame, member: str, method: str, degraded: bool) -> pd.Series | None:
    spec = FULL_SPEC.get(member)
    if degraded and member in DEGRADED_SUBS:
        spec = DEGRADED_SUBS[member]
    if spec is None:
        return None
    col, transform = spec
    if col not in df.columns:
        return None
    if transform == "rank":
        return normalize(df[col], method)
    if transform == "rank_inv":
        return normalize(df[col], method, invert=True)
    if transform == "scale100":
        return df[col] * 100.0
    return df[col]


def weighted_members(
    df: pd.DataFrame, members: dict[str, float], method: str, degraded: bool, label: str
) -> pd.Series | None:
    """Weighted mean of member scores, renormalizing over available members.

    Returns None when no member is available (e.g. the whole trajectory domain
    in degraded mode) so callers can drop the block and renormalize.
    """
    parts, weights = [], []
    for member, w in members.items():
        s = member_score(df, member, method, degraded)
        if s is None:
            log(f"  {label}: dropping {member} (unavailable in this mode)")
            continue
        parts.append(s * w)
        weights.append(w)
    if not parts:
        log(f"  {label}: entire block unavailable in this mode — dropped")
        return None
    return sum(parts) / sum(weights)


def main() -> None:
    var_cfg = load_config("variables.yml")
    w_cfg = load_config("weights.yml")
    method = w_cfg["normalization"]

    access = pd.read_parquet(PROCESSED / "access_svi_ej.parquet")
    access = ensure_geoid(access, "GEOID", 11)

    acs_path = PROCESSED / "acs_tracts_2023.parquet"
    degraded = ACS_SKIPPED_MARKER.exists() or not acs_path.exists()
    df = access.set_index("GEOID")
    if not degraded:
        acs = pd.read_parquet(acs_path).set_index("GEOID")
        trends_path = PROCESSED / "trends_2020tracts.parquet"
        if trends_path.exists():
            trends = pd.read_parquet(trends_path).set_index("GEOID")
            acs = acs.join(trends, how="left")
        dev_path = PROCESSED / "development.parquet"
        if dev_path.exists():
            dev = pd.read_parquet(dev_path).set_index("GEOID")
            acs = acs.join(dev, how="left")
        df = df.join(acs, how="left")
        log(f"full mode: {len(df)} tracts with ACS + access layers")
    else:
        log("DEGRADED MODE: no ACS tables — indices built from SVI EP_* fields")

    # No-data mask: tiny or group-quarters-dominated tracts.
    pop = df["total_pop"] if "total_pop" in df.columns else df["svi_totpop"]
    mask = pop.fillna(0) < w_cfg["no_data"]["min_population"]
    if "group_quarters_share" in df.columns:
        mask |= df["group_quarters_share"] > w_cfg["no_data"]["max_group_quarters_share"]
    log(f"no-data tracts: {mask.sum()} of {len(df)}")

    # --- HSI: domains -> weighted sum -> re-ranked 0-100 -------------------
    domain_scores: dict[str, pd.Series] = {}
    for domain, spec in w_cfg["hsi"].items():
        members = {m: 1.0 for m in spec["members"]}  # equal weight within domain
        s = weighted_members(df, members, method, degraded, f"HSI/{domain}")
        if s is not None:
            domain_scores[domain] = s
            df[f"hsi_{domain}"] = s
    dweights = pd.Series({d: w_cfg["hsi"][d]["weight"] for d in domain_scores})
    raw_hsi = (pd.DataFrame(domain_scores) * dweights).sum(axis=1, min_count=1) / dweights.sum()
    df["HSI"] = normalize(raw_hsi, "percentile")

    # --- HPP: flat weighted indicators -> re-ranked ------------------------
    raw_hpp = weighted_members(df, w_cfg["hpp"], method, degraded, "HPP")
    if raw_hpp is None:
        die("HPP has no available members — inputs missing")
    df["HPP"] = normalize(raw_hpp, "percentile")

    # --- SUIT: need / access / vulnerability blocks ------------------------
    block_scores: dict[str, pd.Series] = {}
    for block, spec in w_cfg["suitability"].items():
        s = weighted_members(df, spec["members"], method, degraded, f"SUIT/{block}")
        if s is not None:
            block_scores[block] = s
            df[f"suit_{block}"] = s
    bw = pd.Series({b: w_cfg["suitability"][b]["weight"] for b in block_scores})
    raw_suit = (pd.DataFrame(block_scores) * bw).sum(axis=1, min_count=1) / bw.sum()
    df["SUIT"] = normalize(raw_suit, "percentile")

    # --- DPI: development probability (full mode with stage-08 inputs) ------
    index_cols = ["HSI", "HPP", "SUIT"]
    if "dpi" in w_cfg and "d_jobs_pct" in df.columns:
        raw_dpi = weighted_members(df, w_cfg["dpi"], method, degraded, "DPI")
        if raw_dpi is not None:
            df["DPI"] = normalize(raw_dpi, "percentile")
            index_cols.append("DPI")
    else:
        log("DPI skipped (no development inputs in this mode)")

    for col in index_cols:
        df[col] = df[col].astype(float)
        df.loc[mask, col] = float("nan")
    df["no_data"] = mask
    scored = df["SUIT"].dropna()
    df["top_decile"] = df["SUIT"] >= scored.quantile(0.9)

    # --- Outputs ------------------------------------------------------------
    meta = {
        "mode": "degraded" if degraded else "full",
        "normalization": method,
        "generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
        "tracts": int(len(df)),
        "no_data_tracts": int(mask.sum()),
    }
    (PROCESSED / "run_meta.json").write_text(json.dumps(meta, indent=2))

    out = df.reset_index()
    out.to_parquet(PROCESSED / "ma_tract_indices.parquet", index=False)

    tracts = gpd.read_file(RAW / var_cfg["sources"]["tracts_cb"]["dest"])
    tracts = ensure_geoid(tracts, "GEOID", 11)[["GEOID", "NAMELSAD", "geometry"]]
    gdf = tracts.merge(out, on="GEOID", how="left").to_crs(var_cfg["projection"]["epsg_storage"])

    # Web bundle: everything the interactive explorer needs — index surfaces,
    # SUIT block scores (for client-side re-weighting), HSI domain scores (for
    # popup bars), and trend/projection fields in display units (pp).
    if "d_rent_burden30" in gdf.columns:
        gdf["d_burden_pp"] = gdf["d_rent_burden30"] * 100
        gdf["proj2030_burden_pct"] = gdf["proj2030_rent_burden30"] * 100
    keep = [c for c in [
        "GEOID", "NAMELSAD", "HSI", "HPP", "SUIT", "DPI",
        "suit_need", "suit_access", "suit_vulnerability",
        "hsi_cost_burden", "hsi_availability", "hsi_trajectory", "hsi_precarity",
        "d_burden_pp", "proj2030_burden_pct", "d_real_rent",
        "transit_score", "ej_share", "svi_overall", "top_decile", "no_data",
        "geometry",
    ] if c in gdf.columns]
    web = gdf[keep].copy()
    for c in web.columns:
        if web[c].dtype.kind == "f":
            web[c] = web[c].round(1)
    for c in ("ej_share", "svi_overall"):  # 0-1 scales need finer precision
        if c in web.columns:
            web[c] = gdf[c].round(3)
    geojson_path = PROCESSED / "ma_tract_indices.geojson"
    try:
        web.to_file(geojson_path, driver="GeoJSON", COORDINATE_PRECISION=5)
    except Exception:  # older GDAL without the layer option
        web.to_file(geojson_path, driver="GeoJSON")

    TABLES.mkdir(parents=True, exist_ok=True)
    table_cols = [c for c in out.columns if c != "geometry"]
    out[table_cols].to_csv(TABLES / "ma_tract_indices.csv", index=False)
    top = gdf.dropna(subset=["SUIT"]).nlargest(len(gdf) // 10, "SUIT")
    top.drop(columns="geometry").to_csv(TABLES / "top_decile_suitability.csv", index=False)

    named = gdf[["GEOID", "NAMELSAD", "HSI", "HPP", "SUIT"]].assign(
        county=lambda d: d["GEOID"].str[:5]
    )
    log(f"top 10 by HSI:\n{named.nlargest(10, 'HSI').to_string(index=False)}")
    log(f"top 10 by SUIT:\n{named.nlargest(10, 'SUIT').to_string(index=False)}")
    log(f"stage 05 complete — mode={meta['mode']}")


if __name__ == "__main__":
    main()
