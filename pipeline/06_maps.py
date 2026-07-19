"""Stage 06 — publication choropleths from the stage-05 indices.

Cartographic discipline (see docs/methodology.md): EPSG:26986 Massachusetts
State Plane, 5 quantile classes, no-data as its own gray legend class, unit
and vintage named in every title, screening-model caption on every image.
Each map is written at 300 dpi plus a smaller _web variant for the README.
"""

import json
import zipfile

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from _util import MAPS, PROCESSED, RAW, ensure_geoid, load_config, log

CAPTION = (
    "Screening model — aggregate tract-level indicators; not a prediction about "
    "individuals.\nData: US Census ACS · CDC/ATSDR SVI 2022 · MassGIS · HUD.  "
    "Projection: EPSG:26986.  Analysis: Maxwell Howe."
)
NO_DATA_KWDS = {"color": "#d9d9d9", "edgecolor": "#bbbbbb", "hatch": "///",
                "label": "No data / suppressed"}


def read_shp_from_zip(zip_path, name_contains: str) -> gpd.GeoDataFrame:
    members = zipfile.ZipFile(zip_path).namelist()
    shp = next(m for m in members if m.lower().endswith(".shp")
               and name_contains.lower() in m.lower())
    return gpd.read_file(f"zip://{zip_path}!{shp}")


def load_layers():
    var_cfg = load_config("variables.yml")
    epsg = var_cfg["projection"]["epsg_analysis"]
    src = {k: RAW / v["dest"] for k, v in var_cfg["sources"].items()}

    tracts = gpd.read_file(src["tracts_cb"]).to_crs(epsg)
    tracts = ensure_geoid(tracts, "GEOID", 11)[["GEOID", "geometry"]]
    counties = gpd.read_file(src["counties_cb"])
    counties = counties[counties["STATEFP"] == "25"].to_crs(epsg)

    idx = pd.read_parquet(PROCESSED / "ma_tract_indices.parquet")
    idx = ensure_geoid(idx, "GEOID", 11)
    gdf = tracts.merge(idx, on="GEOID", how="left")

    meta = json.loads((PROCESSED / "run_meta.json").read_text())
    return gdf, counties, src, meta


def finish(ax, fig, title: str, subtitle: str, out_name: str) -> None:
    ax.set_axis_off()
    ax.set_title(title, fontsize=17, fontweight="bold", loc="left", pad=30)
    ax.text(0, 1.008, subtitle, transform=ax.transAxes, fontsize=10.5,
            color="#444444", va="bottom")
    fig.text(0.01, 0.012, CAPTION, fontsize=7.5, color="#666666", va="bottom")
    fig.tight_layout()
    fig.savefig(MAPS / f"{out_name}.png", dpi=300, bbox_inches="tight",
                facecolor="white")
    fig.savefig(MAPS / f"{out_name}_web.png", dpi=110, bbox_inches="tight",
                facecolor="white")
    plt.close(fig)
    log(f"wrote outputs/maps/{out_name}.png (+_web)")


def quantile_map(gdf, counties, column, cmap, title, subtitle, out_name,
                 line_color="#ffffff"):
    fig, ax = plt.subplots(figsize=(14, 9))
    gdf.plot(ax=ax, column=column, cmap=cmap, scheme="quantiles", k=5,
             edgecolor="none", linewidth=0,
             missing_kwds=NO_DATA_KWDS,
             legend=True,
             legend_kwds={"loc": "lower right", "fmt": "{:.0f}",
                          "title": f"{column} (percentile score)",
                          "fontsize": 9, "title_fontsize": 10,
                          "frameon": True, "framealpha": 1.0,
                          "facecolor": "white", "edgecolor": "#cccccc"})
    counties.boundary.plot(ax=ax, color=line_color, linewidth=0.7, alpha=0.9)
    finish(ax, fig, title, subtitle, out_name)


def diverging_map(gdf, counties, column, title, subtitle, out_name):
    """Manual symmetric classes centered on zero (quantiles would hide the sign)."""
    vals = gdf[column].dropna()
    hi = float(max(abs(vals.quantile(0.05)), abs(vals.quantile(0.95))))
    bins = [-hi, -hi / 2, 0, hi / 2, hi]
    fig, ax = plt.subplots(figsize=(14, 9))
    gdf.plot(ax=ax, column=column, cmap="RdBu_r", scheme="user_defined",
             classification_kwds={"bins": bins},
             edgecolor="none", linewidth=0,
             missing_kwds=NO_DATA_KWDS,
             legend=True,
             legend_kwds={"loc": "lower right", "fmt": "{:+.0f} pp",
                          "title": "Δ share, 2013→2023\n(percentage points)",
                          "fontsize": 9, "title_fontsize": 10,
                          "frameon": True, "framealpha": 1.0,
                          "facecolor": "white", "edgecolor": "#cccccc"})
    counties.boundary.plot(ax=ax, color="#444444", linewidth=0.6, alpha=0.9)
    finish(ax, fig, title, subtitle, out_name)


def priority_map(gdf, counties, src, subtitle):
    epsg = load_config("variables.yml")["projection"]["epsg_analysis"]
    top = gdf.dropna(subset=["SUIT"]).nlargest(max(len(gdf) // 10, 1), "SUIT")
    rapid_arc = read_shp_from_zip(src["mbta_rapid"], "ARC").to_crs(epsg)
    trains_arc = read_shp_from_zip(src["trains"], "ARC").to_crs(epsg)
    if "COMMRAIL" in trains_arc.columns:
        trains_arc = trains_arc[trains_arc["COMMRAIL"].astype(str).str.upper() == "Y"]

    fig, ax = plt.subplots(figsize=(14, 9))
    gdf.plot(ax=ax, color="#eeeae3", edgecolor="#ffffff", linewidth=0.1)
    top.plot(ax=ax, color="#b2264a", edgecolor="none")
    counties.boundary.plot(ax=ax, color="#666666", linewidth=0.6)
    trains_arc.plot(ax=ax, color="#6b5b95", linewidth=0.8, linestyle=(0, (4, 2)))
    rapid_arc.plot(ax=ax, color="#1a3a6b", linewidth=1.4)
    ax.legend(handles=[
        Patch(facecolor="#b2264a", label="Top-decile suitability tracts"),
        Line2D([0], [0], color="#1a3a6b", lw=2, label="MBTA rapid transit"),
        Line2D([0], [0], color="#6b5b95", lw=1.5, linestyle="--", label="Commuter rail"),
    ], loc="lower right", fontsize=9, framealpha=1.0, facecolor="white",
        edgecolor="#cccccc")
    finish(ax, fig,
           "Priority tracts for supportive-housing investment — Massachusetts",
           subtitle, "priority_tracts")


def main() -> None:
    MAPS.mkdir(parents=True, exist_ok=True)
    gdf, counties, src, meta = load_layers()
    mode_tag = " — DEGRADED MODE (no ACS key; SVI-derived)" if meta["mode"] == "degraded" else ""
    vintage = "ACS 2019–2023 · census tracts (2020)" + mode_tag

    quantile_map(gdf, counties, "HSI", "YlOrRd",
                 "Housing Stress Index — Massachusetts",
                 vintage, "housing_stress_index", line_color="#555555")
    quantile_map(gdf, counties, "SUIT", "viridis",
                 "Supportive-Housing Suitability Index — Massachusetts",
                 vintage, "suitability_index", line_color="#ffffff")
    quantile_map(gdf, counties, "HPP", "magma",
                 "Homelessness Pressure — proxy composite — Massachusetts",
                 "Proxy of literature-based correlates — NOT observed homelessness "
                 "(PIT counts exist only at CoC level) · " + vintage,
                 "homelessness_pressure_proxy", line_color="#ffffff")

    if "DPI" in gdf.columns and gdf["DPI"].notna().any():
        quantile_map(gdf, counties, "DPI", "plasma",
                     "Development Probability Index — Massachusetts",
                     "Job growth (LODES 2013–2022) · county permit momentum (BPS) · "
                     "demand-side trends · " + vintage,
                     "development_probability", line_color="#ffffff")
    else:
        log("skipping DPI map (no development inputs in this mode)")

    if "d_rent_burden30" in gdf.columns and gdf["d_rent_burden30"].notna().any():
        gdf = gdf.assign(d_rent_burden30=gdf["d_rent_burden30"] * 100)  # pp for display
        diverging_map(gdf, counties, "d_rent_burden30",
                      "Change in renter cost burden, 2013 → 2023 — Massachusetts",
                      "Share of renter households paying ≥30% of income · "
                      "red = worsening · census tracts (2013 apportioned to 2020 lines)",
                      "trend_rent_burden")
    else:
        log("skipping trend map (no ACS trend data in this mode)")

    priority_map(gdf, counties, src, vintage)
    log("stage 06 complete")


if __name__ == "__main__":
    main()
