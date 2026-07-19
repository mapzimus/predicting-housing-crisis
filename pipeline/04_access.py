"""Stage 04 — opportunity-access and vulnerability layers, joined on GEOID.

Pure transforms over stage-01 downloads (no network, no key):
- transit access: banded distance from each tract's representative point to the
  nearest MBTA rapid-transit stop and commuter-rail station (EPSG:26986 meters)
- EJ share: fraction of each tract's land area inside a MassGIS 2020
  Environmental Justice block group
- CDC SVI 2022: overall + socioeconomic percentile ranks, plus the EP_* fields
  that power degraded (keyless) mode

Output: data/processed/access_svi_ej.parquet
"""

import zipfile

import geopandas as gpd
import pandas as pd

from _util import PROCESSED, RAW, ROOT, die, ensure_geoid, load_config, log

SVI_KEEP = {
    "RPL_THEMES": "svi_overall",
    "RPL_THEME1": "svi_socioeconomic",
    "E_TOTPOP": "svi_totpop",
    # ACS-derived percent fields used only when the pipeline runs keyless.
    "EP_HBURD": "ep_cost_burden",
    "EP_POV150": "ep_poverty150",
    "EP_UNEMP": "ep_unemployed",
    "EP_CROWD": "ep_overcrowded",
    "EP_MUNIT": "ep_multiunit",
}


def read_shp_from_zip(zip_path, name_contains: str) -> gpd.GeoDataFrame:
    members = zipfile.ZipFile(zip_path).namelist()
    shps = [m for m in members if m.lower().endswith(".shp")]
    match = [m for m in shps if name_contains.lower() in m.lower()]
    if not match:
        die(f"no .shp matching {name_contains!r} in {zip_path} (found {shps})")
    log(f"reading {match[0]} from {zip_path.name}")
    return gpd.read_file(f"zip://{zip_path}!{match[0]}")


def band_score(dist_m: pd.Series, bands: list[dict]) -> pd.Series:
    score = pd.Series(float(bands[-1]["score"]), index=dist_m.index)
    for band in reversed(bands):
        if band["max_m"] is not None:
            score = score.mask(dist_m <= band["max_m"], float(band["score"]))
    return score.where(dist_m.notna())


def nearest_distance(points: gpd.GeoDataFrame, targets: gpd.GeoDataFrame) -> pd.Series:
    joined = gpd.sjoin_nearest(
        points[["GEOID", "geometry"]], targets[["geometry"]], distance_col="dist_m"
    )
    # A tie (two equally-near stations) duplicates the row; keep one.
    return joined.groupby("GEOID")["dist_m"].min()


def main() -> None:
    var_cfg = load_config("variables.yml")
    w_cfg = load_config("weights.yml")
    epsg = var_cfg["projection"]["epsg_analysis"]
    src = {k: RAW / v["dest"] for k, v in var_cfg["sources"].items()}

    tracts = gpd.read_file(src["tracts_cb"]).to_crs(epsg)
    tracts = ensure_geoid(tracts, "GEOID", 11)
    pts = tracts[["GEOID"]].copy()
    pts["geometry"] = tracts.representative_point()
    pts = gpd.GeoDataFrame(pts, geometry="geometry", crs=tracts.crs)
    log(f"{len(tracts)} tract polygons loaded")

    # --- Transit -----------------------------------------------------------
    rapid = read_shp_from_zip(src["mbta_rapid"], "NODE").to_crs(epsg)
    trains = read_shp_from_zip(src["trains"], "NODE").to_crs(epsg)
    log(f"rapid-transit node columns: {list(rapid.columns)}")
    log(f"train node columns: {list(trains.columns)}")
    if "C_RAILSTAT" in trains.columns:
        commuter = trains[trains["C_RAILSTAT"].astype(str).str.upper() == "Y"]
        log(f"commuter-rail stations via C_RAILSTAT=Y: {len(commuter)}")
    elif "STATION" in trains.columns:
        commuter = trains[trains["STATION"].notna() & (trains["STATION"] != "")]
        log(f"commuter-rail stations via STATION not-null: {len(commuter)}")
    else:
        commuter = trains
        log(f"WARNING: no station flag column found; using all {len(trains)} rail nodes")
    if len(commuter) == 0:
        die("commuter-rail station filter matched nothing — inspect trains layer")

    dist_rapid = nearest_distance(pts, rapid)
    dist_commuter = nearest_distance(pts, commuter)
    out = pts[["GEOID"]].set_index("GEOID")
    out["dist_rapid_m"] = dist_rapid
    out["dist_commuter_m"] = dist_commuter
    bands = w_cfg["transit_bands"]
    rapid_score = band_score(out["dist_rapid_m"], bands)
    commuter_score = band_score(out["dist_commuter_m"], bands) * w_cfg["commuter_rail_factor"]
    out["transit_score"] = pd.concat([rapid_score, commuter_score], axis=1).max(axis=1)

    # --- EJ area share -----------------------------------------------------
    ej = read_shp_from_zip(src["ej2020"], "").to_crs(epsg)
    ej_union = gpd.GeoDataFrame(geometry=[ej.union_all()], crs=ej.crs)
    inter = gpd.overlay(
        tracts[["GEOID", "geometry"]], ej_union, how="intersection", keep_geom_type=False
    )
    ej_area = inter.assign(a=inter.area).groupby("GEOID")["a"].sum()
    out["ej_share"] = (ej_area / tracts.set_index("GEOID").area).clip(0, 1).fillna(0.0)

    # --- SVI ---------------------------------------------------------------
    svi = pd.read_csv(src["svi_ma"], dtype={"FIPS": str})
    svi = ensure_geoid(svi, "FIPS", 11)
    missing = [c for c in SVI_KEEP if c not in svi.columns]
    if missing:
        die(f"SVI columns missing: {missing}")
    svi = svi.set_index("FIPS")[list(SVI_KEEP)].rename(columns=SVI_KEEP)
    svi = svi.mask(svi <= -999)  # CDC sentinel
    out = out.join(svi, how="left")

    svi_loss = out["svi_overall"].isna().mean()
    log(f"SVI join: {svi_loss:.1%} of tracts without SVI values")
    if svi_loss > 0.05:
        die("SVI join losing >5% of tracts — GEOID vintage mismatch?")

    out.reset_index().to_parquet(PROCESSED / "access_svi_ej.parquet", index=False)

    # Simplified transit geometry for the web explorer overlay (EPSG:4326).
    rapid_arc = read_shp_from_zip(src["mbta_rapid"], "ARC").to_crs(epsg)
    trains_arc = read_shp_from_zip(src["trains"], "ARC").to_crs(epsg)
    if "COMMRAIL" in trains_arc.columns:
        trains_arc = trains_arc[trains_arc["COMMRAIL"].astype(str).str.upper() == "Y"]
    lines = gpd.GeoDataFrame(
        {"kind": ["rapid"] * len(rapid_arc) + ["commuter"] * len(trains_arc)},
        geometry=list(rapid_arc.geometry.simplify(80)) + list(trains_arc.geometry.simplify(80)),
        crs=rapid_arc.crs,
    ).to_crs(4326)
    stations = gpd.GeoDataFrame(
        {"kind": ["rapid"] * len(rapid) + ["commuter"] * len(commuter)},
        geometry=list(rapid.geometry) + list(commuter.geometry),
        crs=rapid.crs,
    ).to_crs(4326)
    for gdf_out, name in ((lines, "transit_lines"), (stations, "transit_stations")):
        path = PROCESSED / f"{name}.geojson"
        try:
            gdf_out.to_file(path, driver="GeoJSON", COORDINATE_PRECISION=5)
        except Exception:
            gdf_out.to_file(path, driver="GeoJSON")
        log(f"wrote {path.relative_to(PROCESSED.parent.parent)} ({len(gdf_out)} features)")

    # Face-validity: dense Suffolk should sit far closer to rapid transit
    # than rural Berkshire.
    by_county = out.reset_index().assign(county=lambda d: d["GEOID"].str[:5])
    suffolk = by_county.loc[by_county["county"] == "25025", "dist_rapid_m"].median()
    berkshire = by_county.loc[by_county["county"] == "25003", "dist_rapid_m"].median()
    log(f"median rapid-transit distance — Suffolk {suffolk:,.0f} m, Berkshire {berkshire:,.0f} m")
    if not suffolk < berkshire:
        die("sanity check failed: Suffolk should be nearer rapid transit than Berkshire")
    log("stage 04 complete")


if __name__ == "__main__":
    main()
