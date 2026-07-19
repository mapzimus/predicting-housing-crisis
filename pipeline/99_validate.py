"""Stage 99 — QA battery over every produced artifact.

Hard failures exit nonzero; soft anomalies print WARNING and keep going.
Checks adapt to the run mode recorded by stage 05 (full vs degraded).
"""

import json
import sys

import pandas as pd

from _util import PROCESSED, RAW, TABLES, load_config, log

FAILURES: list[str] = []
WARNINGS: list[str] = []


def check(ok: bool, msg: str, hard: bool = True) -> None:
    if ok:
        log(f"PASS  {msg}")
    elif hard:
        FAILURES.append(msg)
        log(f"FAIL  {msg}")
    else:
        WARNINGS.append(msg)
        log(f"WARN  {msg}")


def main() -> None:
    var_cfg = load_config("variables.yml")
    src = {k: RAW / v["dest"] for k, v in var_cfg["sources"].items()}

    # --- Raw files ----------------------------------------------------------
    for name, path in src.items():
        check(path.exists() and path.stat().st_size > 0, f"raw file present: {name}")

    meta_path = PROCESSED / "run_meta.json"
    check(meta_path.exists(), "run_meta.json present (stage 05 ran)")
    if not meta_path.exists():
        finish()
    meta = json.loads(meta_path.read_text())
    mode = meta["mode"]
    log(f"run mode: {mode}")

    # --- ACS tables (full mode only) ---------------------------------------
    exp = var_cfg["study_area"]["expected_tracts_2020"]
    if mode == "full":
        acs = pd.read_parquet(PROCESSED / "acs_tracts_2023.parquet")
        check(exp - 20 <= len(acs) <= exp + 40, f"2023 tract count {len(acs)} ≈ {exp}")
        check(acs["GEOID"].str.fullmatch(r"\d{11}").all(), "2023 GEOIDs are 11-digit strings")
        check(acs["GEOID"].is_unique, "2023 GEOIDs unique")
        base = pd.read_parquet(PROCESSED / "acs_tracts_2013.parquet")
        exp13 = var_cfg["study_area"]["expected_tracts_2010"]
        check(abs(len(base) - exp13) <= 30, f"2013 tract count {len(base)} ≈ {exp13}")
        check(
            acs["pct_rent_burden30"].dropna().between(0, 1).all(),
            "rent-burden shares in [0,1]",
        )

        # Statewide medians: population-weighted tract aggregation should sit
        # within 10% of the true state-level API values.
        st = pd.read_parquet(PROCESSED / "acs_state_checks.parquet").iloc[0]
        for tract_col, state_col in [
            ("median_hh_income", "state_median_hh_income"),
            ("median_gross_rent", "state_median_gross_rent"),
        ]:
            w = acs["households"].where(acs[tract_col].notna())
            approx = (acs[tract_col] * w).sum() / w.sum()
            truth = float(st[state_col])
            ratio = approx / truth
            check(
                0.9 <= ratio <= 1.1,
                f"{tract_col}: weighted tract mean {approx:,.0f} vs state {truth:,.0f} "
                f"(ratio {ratio:.2f})",
            )

        trends = pd.read_parquet(PROCESSED / "trends_2020tracts.parquet")
        pop = acs.set_index("GEOID")["total_pop"]
        populated = pop[pop > 0].index
        cov = trends.set_index("GEOID")["base_pct_rent_burden30"].reindex(populated).notna().mean()
        check(cov >= 0.97, f"crosswalk baseline coverage {cov:.1%} ≥ 97%")

    # --- Access / SVI / EJ ---------------------------------------------------
    access = pd.read_parquet(PROCESSED / "access_svi_ej.parquet")
    check(exp - 20 <= len(access) <= exp + 40, f"access table tract count {len(access)}")
    check(
        access["svi_overall"].dropna().between(0, 1).all()
        and access["svi_socioeconomic"].dropna().between(0, 1).all(),
        "SVI RPL fields in [0,1] after sentinel handling",
    )
    check(access["svi_overall"].isna().mean() < 0.05, "SVI join loss < 5%")
    check(access["ej_share"].between(0, 1).all(), "EJ share in [0,1]")
    county = access["GEOID"].str[:5]
    suffolk = access.loc[county == "25025", "dist_rapid_m"].median()
    berkshire = access.loc[county == "25003", "dist_rapid_m"].median()
    check(suffolk < berkshire, f"Suffolk nearer rapid transit than Berkshire "
                               f"({suffolk:,.0f} m < {berkshire:,.0f} m)")

    # --- Indices -------------------------------------------------------------
    idx = pd.read_parquet(PROCESSED / "ma_tract_indices.parquet")
    for col in ("HSI", "HPP", "SUIT"):
        vals = idx[col].dropna()
        check(len(vals) > 0 and vals.between(0, 100).all(), f"{col} scores in [0,100]")
    nd_share = idx["no_data"].mean()
    check(nd_share < 0.05, f"no-data share {nd_share:.1%} < 5%", hard=False)
    corr = idx[["HSI", "svi_overall"]].corr().iloc[0, 1]
    check(0.2 <= corr <= 0.95, f"HSI vs SVI correlation {corr:.2f} plausibly positive",
          hard=False)

    if "DPI" in idx.columns:
        dpi = idx["DPI"].dropna()
        check(len(dpi) > 0 and dpi.between(0, 100).all(), "DPI scores in [0,100]")
        check(
            {"suit_need", "suit_access", "suit_vulnerability"} <= set(idx.columns),
            "SUIT block scores exported (web re-weighting inputs)",
        )
    check((PROCESSED / "ma_tract_indices.geojson").exists(), "GeoJSON export present")
    check((PROCESSED / "transit_lines.geojson").exists(), "transit lines export present",
          hard=False)
    check((PROCESSED / "transit_stations.geojson").exists(), "transit stations export present",
          hard=False)
    check((TABLES / "ma_tract_indices.csv").exists(), "CSV export present")
    check((TABLES / "top_decile_suitability.csv").exists(), "top-decile table present")

    # --- HUD PIT (context/validation layer) ----------------------------------
    try:
        pit = pd.read_excel(src["hud_pit"], sheet_name="2024", engine="pyxlsb")
        coc_col = next(c for c in pit.columns if str(c).startswith("CoC Number"))
        overall_col = next(c for c in pit.columns if str(c).startswith("Overall Homeless"))
        ma = pit[pit[coc_col].astype(str).str.startswith("MA-")]
        total = pd.to_numeric(ma[overall_col], errors="coerce").sum()
        log(f"HUD PIT 2024: {len(ma)} MA CoCs, overall homeless = {total:,.0f} "
            "(eyeball vs published AHAR Massachusetts figure)")
        check(10_000 <= total <= 50_000, f"MA PIT 2024 total {total:,.0f} in plausible band")
    except Exception as exc:  # noqa: BLE001 — PIT is a validation layer, not an input
        check(False, f"PIT workbook readable ({exc})", hard=False)

    finish()


def finish() -> None:
    log(f"validation: {len(FAILURES)} failures, {len(WARNINGS)} warnings")
    if FAILURES:
        sys.exit(1)
    log("stage 99 complete — all hard checks green")
    sys.exit(0)


if __name__ == "__main__":
    main()
