"""Stage 07 (optional) — maximal-coverage site-selection demo.

Stage 3 of the methodology's four-stage workflow: a small Maximal Covering
Location Problem (Church & ReVelle 1974 [verify]) over the suitability
surface. Choose p tracts from the top suitability quintile so that the largest
share of burdened renter demand lies within the coverage radius.

This is a planning demo, not a siting decision: demand is proxied by
burden-weighted renter households at tract centroids and coverage by a fixed
radius. docs/roadmap.md Phase 2 gives optimization a full treatment.

Run: make optimize   Output: outputs/tables/selected_sites.csv + map
"""

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import pulp
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from scipy.spatial import cKDTree

from _util import MAPS, PROCESSED, RAW, TABLES, die, ensure_geoid, load_config, log

P_SITES = 25
RADIUS_M = 5_000


def main() -> None:
    var_cfg = load_config("variables.yml")
    epsg = var_cfg["projection"]["epsg_analysis"]

    idx = pd.read_parquet(PROCESSED / "ma_tract_indices.parquet")
    idx = ensure_geoid(idx, "GEOID", 11)
    tracts = gpd.read_file(RAW / var_cfg["sources"]["tracts_cb"]["dest"]).to_crs(epsg)
    tracts = ensure_geoid(tracts, "GEOID", 11)
    gdf = tracts[["GEOID", "NAMELSAD", "geometry"]].merge(idx, on="GEOID", how="inner")
    gdf["pt"] = gdf.representative_point()

    # Demand: burdened renter households (full mode) or an SVI-based stand-in.
    if {"renter_occupied", "pct_rent_burden30"} <= set(gdf.columns) and gdf[
        "pct_rent_burden30"
    ].notna().any():
        gdf["demand"] = (gdf["renter_occupied"] * gdf["pct_rent_burden30"]).fillna(0.0)
        demand_label = "burdened renter households"
    elif {"svi_totpop", "ep_cost_burden"} <= set(gdf.columns):
        gdf["demand"] = (gdf["svi_totpop"] * gdf["ep_cost_burden"] / 100.0).fillna(0.0)
        demand_label = "SVI cost-burdened population (degraded mode)"
    else:
        die("no demand columns available — run stage 05 first")
    log(f"demand = {demand_label}; total {gdf['demand'].sum():,.0f}")

    scored = gdf.dropna(subset=["SUIT"])
    candidates = scored[scored["SUIT"] >= scored["SUIT"].quantile(0.8)].reset_index(drop=True)
    log(f"{len(candidates)} candidate tracts (top suitability quintile)")

    demand_xy = [(g.x, g.y) for g in gdf["pt"]]
    cand_xy = [(g.x, g.y) for g in candidates["pt"]]
    tree = cKDTree(cand_xy)
    covers = tree.query_ball_point(demand_xy, r=RADIUS_M)  # per demand tract: candidate idxs

    prob = pulp.LpProblem("maximal_coverage", pulp.LpMaximize)
    x = pulp.LpVariable.dicts("site", range(len(candidates)), cat="Binary")
    y = pulp.LpVariable.dicts("covered", range(len(gdf)), cat="Binary")
    prob += pulp.lpSum(gdf["demand"].iloc[i] * y[i] for i in range(len(gdf)))
    prob += pulp.lpSum(x.values()) == P_SITES
    for i, cand_idxs in enumerate(covers):
        if cand_idxs:
            prob += y[i] <= pulp.lpSum(x[j] for j in cand_idxs)
        else:
            prob += y[i] == 0
    status = prob.solve(pulp.PULP_CBC_CMD(msg=False))
    if pulp.LpStatus[status] != "Optimal":
        die(f"solver status {pulp.LpStatus[status]}")

    chosen = candidates.loc[[j for j in range(len(candidates)) if x[j].value() > 0.5]]
    covered = sum(gdf["demand"].iloc[i] for i in range(len(gdf)) if y[i].value() > 0.5)
    share = covered / gdf["demand"].sum()
    log(f"{P_SITES} sites cover {covered:,.0f} of {gdf['demand'].sum():,.0f} "
        f"demand ({share:.1%}) within {RADIUS_M/1000:.0f} km")

    TABLES.mkdir(parents=True, exist_ok=True)
    chosen.drop(columns=["geometry", "pt"]).to_csv(TABLES / "selected_sites.csv", index=False)

    # Sites as points for the web explorer overlay.
    sites = gpd.GeoDataFrame(
        chosen[["GEOID", "NAMELSAD", "SUIT", "demand"]].round(1),
        geometry=list(chosen["pt"]), crs=gdf.crs,
    ).to_crs(4326)
    sites_path = PROCESSED / "optimized_sites.geojson"
    try:
        sites.to_file(sites_path, driver="GeoJSON", COORDINATE_PRECISION=5)
    except Exception:
        sites.to_file(sites_path, driver="GeoJSON")
    log(f"wrote {sites_path.name} ({len(sites)} sites)")

    counties = gpd.read_file(RAW / var_cfg["sources"]["counties_cb"]["dest"])
    counties = counties[counties["STATEFP"] == "25"].to_crs(epsg)
    fig, ax = plt.subplots(figsize=(14, 9))
    gdf.plot(ax=ax, column="SUIT", cmap="viridis", scheme="quantiles", k=5,
             edgecolor="none", missing_kwds={"color": "#d9d9d9", "hatch": "///"})
    counties.boundary.plot(ax=ax, color="#ffffff", linewidth=0.7)
    ax.scatter([g.x for g in chosen["pt"]], [g.y for g in chosen["pt"]],
               s=90, marker="*", color="#ff4d4d", edgecolor="#ffffff",
               linewidth=0.8, zorder=5)
    ax.legend(handles=[
        Line2D([0], [0], marker="*", color="none", markerfacecolor="#ff4d4d",
               markeredgecolor="white", markersize=15,
               label=f"Selected sites (p={P_SITES})"),
        Patch(facecolor="#3b528b", label="Suitability quantiles (viridis)"),
    ], loc="lower right", fontsize=9)
    ax.set_axis_off()
    ax.set_title(
        f"Maximal-coverage demo: {P_SITES} sites, {RADIUS_M/1000:.0f} km radius — "
        f"{share:.0%} of {demand_label} covered",
        fontsize=15, fontweight="bold", loc="left", pad=12)
    fig.tight_layout()
    fig.savefig(MAPS / "optimized_sites.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(MAPS / "optimized_sites_web.png", dpi=110, bbox_inches="tight", facecolor="white")
    log("stage 07 complete — outputs/maps/optimized_sites.png")


if __name__ == "__main__":
    main()
