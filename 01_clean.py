"""
==============================================================================
Carbon Pricing Coverage Overlap Analysis — Japan Case
Script:  01_clean.py
Purpose: Ingest raw data files, extract relevant 2023 figures, validate
         against known totals, and write clean outputs to data/processed/.
==============================================================================
Case:          Japan Carbon Tax × GX-ETS × Tokyo CaT × Saitama ETS
Estimation tier:
  - Carbon Tax × Tokyo CaT        : Tier 2 (near-100% by design; documented)
  - Carbon Tax × Saitama ETS      : Tier 2 (same)
  - Carbon Tax × GX-ETS           : Tier 2/3 (combustion share of GX-ETS)
  - GX-ETS × Tokyo CaT            : Tier 3 (log-normal distribution)
  - GX-ETS × Saitama ETS          : Tier 3 (log-normal distribution)
Reference year: Calendar year 2023
  - Japan GHG Inventory & IEA     : calendar year 2023
  - Tokyo CaT                     : FY2023 (Apr 2023-Mar 2024) used as proxy
  - Saitama ETS                   : FY2022 (Apr 2022-Mar 2023) used as proxy
    [LIMITATION] Both sub-national figures carry fiscal/calendar mismatch;
    documented in docs/data_sources.md.

Key assumptions:
  A. GX-ETS covers CO2 only (combustion + process CO2). No non-CO2 GHGs.
  B. Tokyo CaT and Saitama ETS cover CO2 from energy combustion only.
  C. Carbon Tax scope = 1.A Fuel Combustion CO2. No exemptions beyond
     international bunkers.
  D. GX-ETS denominator = national GHG total excl. LULUCF, incl. indirect CO2.
  E. GX-ETS covered fraction = 60% of national GHG total (METI Jan 2026).
  F. International bunkers excluded from carbon tax base and inventory totals.
==============================================================================
"""

import logging
from pathlib import Path

import pandas as pd
import numpy as np

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
REPO = Path(__file__).resolve().parents[1]
RAW  = REPO / "data" / "raw"
PROC = REPO / "data" / "processed"
PROC.mkdir(parents=True, exist_ok=True)

GIO_FILE = RAW / "L5-7gas_2025_gioweb_1_0.xlsx"
IEA_FILE = RAW / "IEA_japan.xlsx"

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants — hardcoded from official programme sources
# ---------------------------------------------------------------------------
# Tokyo CaT — FY2023 (Apr 2023–Mar 2024)
# Source: Tokyo Metropolitan Government Cap-and-Trade FY2023 compliance report
# LIMITATION: FY2023 used as CY2023 proxy; +/-1 quarter mismatch documented.
TOKYO_CAT_COVERED_KTCO2  = 11_320.0   # kt CO2 (11.32 Mt)
TOKYO_CAT_FACILITIES     = 1_200      # approx facility count FY2023
TOKYO_CAT_THRESHOLD_KL   = 1_500      # kL crude oil equivalent per 3-yr avg

# Saitama ETS — FY2022 (Apr 2022–Mar 2023)
# Source: Saitama Prefecture Target-setting ETS FY2022 annual report
# LIMITATION: FY2022 used as CY2023 proxy; FY2023 data not published.
#             +/-3 quarter mismatch; wider uncertainty applies.
SAITAMA_ETS_COVERED_KTCO2 = 6_300.0  # kt CO2 (6.3 Mt)
SAITAMA_ETS_FACILITIES    = 564       # facility count FY2023 (registry)
SAITAMA_ETS_THRESHOLD_KL  = 1_500     # same threshold as Tokyo CaT

# GX-ETS — implemented (binding) phase
# Source: METI GX-ETS Working Group January 2026
# Denominator: national GHG total excl. LULUCF, incl. indirect CO2
GXETS_COVERAGE_FRACTION  = 0.60
GXETS_THRESHOLD_TCO2     = 100_000    # tCO2/year direct emissions


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
def find_year_col(df: pd.DataFrame, year: int, year_row_index: int) -> int:
    year_row = df.iloc[year_row_index]
    for col_idx, val in enumerate(year_row):
        if val == float(year) or val == year:
            return col_idx
    raise ValueError(f"Year {year} not found in row {year_row_index}")


# ---------------------------------------------------------------------------
# 1. GIO — Summary sheet scalars
# ---------------------------------------------------------------------------
def extract_gio_summary(year: int = 2023) -> dict:
    log.info("Reading GIO 1.Summary sheet ...")
    df = pd.read_excel(GIO_FILE, sheet_name="1.Summary", header=None, engine="openpyxl")
    col = find_year_col(df, year, year_row_index=3)

    # Row indices verified against file (AR5 GWPs; units already Mt CO2eq in this sheet)
    rows = {
        "co2_total_mtco2eq":         (4,  1.0),
        "co2_energy_mtco2":          (5,  1.0),
        "co2_nonenergy_mtco2":       (6,  1.0),
        "ch4_mtco2eq":               (7,  1.0),
        "n2o_mtco2eq":               (8,  1.0),
        "fgas_mtco2eq":              (9,  1.0),
        "total_excl_lulucf_mtco2eq": (14, 1.0),
    }
    result = {"year": year, "source": "GIO_2025_UNFCCC_submission"}
    for key, (row_i, scale) in rows.items():
        result[key] = df.iloc[row_i, col] * scale
    return result


# ---------------------------------------------------------------------------
# 2. GIO — Annex UN-GHGs: IPCC sector breakdown in kt CO2eq
# ---------------------------------------------------------------------------
def extract_gio_annex_sectors(year: int = 2023) -> pd.DataFrame:
    log.info("Reading GIO 14.Annex (UN-GHGs) sheet ...")
    df = pd.read_excel(GIO_FILE, sheet_name="14.\u3010Annex\u3011UN-GHGs",
                       header=None, engine="openpyxl")
    col = find_year_col(df, year, year_row_index=5)

    records = []
    for i in range(6, 180):
        row = df.iloc[i]
        val = row.iloc[col]
        if not (isinstance(val, (int, float)) and not isinstance(val, bool)
                and pd.notna(val)):
            continue
        label = None
        for c in range(23, 28):
            v = row.iloc[c]
            if pd.notna(v) and isinstance(v, str):
                label = v.strip()
                break
        if label:
            records.append({"sector_label": label, "kt_co2eq": val, "year": year})
    return pd.DataFrame(records)


# ---------------------------------------------------------------------------
# 3. GIO — CO2-sector: supply-side pre-electricity-allocation breakdown
# ---------------------------------------------------------------------------
def extract_gio_co2_sector_detail(year: int = 2023) -> pd.DataFrame:
    log.info("Reading GIO 2.CO2-sector sheet (supply-side, pre-allocation) ...")
    df = pd.read_excel(GIO_FILE, sheet_name="2.CO2-sector", header=None, engine="openpyxl")
    col = find_year_col(df, year, year_row_index=3)

    records = []
    for i in range(4, 70):
        row = df.iloc[i]
        val = row.iloc[col]
        if not (isinstance(val, (int, float)) and not isinstance(val, bool)
                and pd.notna(val)):
            continue
        label = None
        for c in range(21, 26):
            v = row.iloc[c]
            if pd.notna(v) and isinstance(v, str):
                label = v.strip()
                break
        if label:
            records.append({"sector_label": label, "kt_co2": val, "year": year})
    return pd.DataFrame(records)


# ---------------------------------------------------------------------------
# 4. Build instrument parameters table
# ---------------------------------------------------------------------------
def build_instrument_table(gio_summary: dict) -> pd.DataFrame:
    national_ghg    = gio_summary["total_excl_lulucf_mtco2eq"]
    co2_combustion  = gio_summary["co2_energy_mtco2"]
    gxets_covered   = national_ghg * GXETS_COVERAGE_FRACTION

    records = [
        {
            "instrument":               "Japan Carbon Tax",
            "type":                     "Carbon Tax",
            "level":                    "National",
            "reference_year":           2023,
            "reference_period":         "CY2023",
            "covered_ktco2eq":          co2_combustion * 1_000,
            "covered_mtco2eq":          co2_combustion,
            "gas_scope":                "CO2 combustion only",
            "threshold":                "None (upstream levy on fuel sales)",
            "coverage_fraction_national": co2_combustion / national_ghg,
            "estimation_tier":          "N/A — upstream, full combustion CO2 by design",
            "source":                   "GIO 2025; 1.A Fuel Combustion",
            "notes":                    "No facility threshold. Intl bunkers excluded.",
        },
        {
            "instrument":               "Japan ETS (GX-ETS)",
            "type":                     "ETS",
            "level":                    "National",
            "reference_year":           2023,
            "reference_period":         "CY2023",
            "covered_ktco2eq":          gxets_covered * 1_000,
            "covered_mtco2eq":          gxets_covered,
            "gas_scope":                "CO2 only (combustion + process CO2)",
            "threshold":                f">= {GXETS_THRESHOLD_TCO2:,} tCO2/yr direct",
            "coverage_fraction_national": GXETS_COVERAGE_FRACTION,
            "estimation_tier":          "Tier 2/3",
            "source":                   "METI GX-ETS Working Group Jan 2026",
            "notes":                    (
                f"60% of national GHG excl.LULUCF incl.indirect CO2 "
                f"({national_ghg:.1f} Mt CO2eq). Binding phase. "
                "No prefecture breakdown available."
            ),
        },
        {
            "instrument":               "Tokyo Cap-and-Trade",
            "type":                     "ETS",
            "level":                    "Sub-national (Tokyo Metro)",
            "reference_year":           2023,
            "reference_period":         "FY2023 proxy (Apr 2023-Mar 2024)",
            "covered_ktco2eq":          TOKYO_CAT_COVERED_KTCO2,
            "covered_mtco2eq":          TOKYO_CAT_COVERED_KTCO2 / 1_000,
            "gas_scope":                "CO2 energy combustion only",
            "threshold":                f">= {TOKYO_CAT_THRESHOLD_KL:,} kL crude oil eq / 3yr avg",
            "coverage_fraction_national": (TOKYO_CAT_COVERED_KTCO2 / 1_000) / national_ghg,
            "estimation_tier":          "Tier 2/3",
            "source":                   "Tokyo Metro Gov FY2023 compliance report",
            "notes":                    (
                f"~{TOKYO_CAT_FACILITIES:,} facilities. "
                "FY2023 = CY2023 proxy; +/-1 quarter fiscal mismatch."
            ),
        },
        {
            "instrument":               "Saitama ETS",
            "type":                     "ETS",
            "level":                    "Sub-national (Saitama Prefecture)",
            "reference_year":           2023,
            "reference_period":         "FY2022 proxy (Apr 2022-Mar 2023)",
            "covered_ktco2eq":          SAITAMA_ETS_COVERED_KTCO2,
            "covered_mtco2eq":          SAITAMA_ETS_COVERED_KTCO2 / 1_000,
            "gas_scope":                "CO2 energy combustion only",
            "threshold":                f">= {SAITAMA_ETS_THRESHOLD_KL:,} kL crude oil eq / 3yr avg",
            "coverage_fraction_national": (SAITAMA_ETS_COVERED_KTCO2 / 1_000) / national_ghg,
            "estimation_tier":          "Tier 2/3",
            "source":                   "Saitama Prefecture FY2022 ETS annual report",
            "notes":                    (
                f"{SAITAMA_ETS_FACILITIES} facilities (FY2023 registry). "
                "FY2022 = CY2023 proxy; FY2023 not published. +/-3 quarter mismatch; wider uncertainty."
            ),
        },
    ]
    return pd.DataFrame(records)


# ---------------------------------------------------------------------------
# 5. Validation
# ---------------------------------------------------------------------------
def validate(gio_summary: dict, annex_df: pd.DataFrame) -> None:
    log.info("--- VALIDATION ---")
    tol = 0.005   # 0.5% tolerance

    # V1: energy CO2 + non-energy CO2 = total CO2
    calc = gio_summary["co2_energy_mtco2"] + gio_summary["co2_nonenergy_mtco2"]
    exp  = gio_summary["co2_total_mtco2eq"]
    d    = abs(calc - exp) / exp
    log.info(f"  [{'PASS' if d < tol else 'FAIL'}] Energy+NonEnergy CO2 sum: "
             f"{calc:.2f} vs {exp:.2f} Mt ({d*100:.3f}%)")

    # V2: Annex CO2 section total vs Summary CO2 total (compare CO2-only, both should match)
    row = annex_df[annex_df["sector_label"].str.contains(
        "Excluding LULUCF, Including Indirect CO2", na=False, regex=False)]
    if not row.empty:
        # First match = CO2 section total (~988 Mt); compare to Summary CO2 total
        annex_co2_mt = row.iloc[0]["kt_co2eq"] / 1_000
        exp_co2_mt   = gio_summary["co2_total_mtco2eq"]
        d            = abs(annex_co2_mt - exp_co2_mt) / exp_co2_mt
        log.info(f"  [{'PASS' if d < tol else 'FAIL'}] Annex CO2 total vs Summary CO2: "
                 f"{annex_co2_mt:.2f} vs {exp_co2_mt:.2f} Mt ({d*100:.3f}%)")

    # V3: GX-ETS plausibility (should be < combustion CO2 + process CO2)
    nat = gio_summary["total_excl_lulucf_mtco2eq"]
    gxets = nat * GXETS_COVERAGE_FRACTION
    co2_scope = gio_summary["co2_total_mtco2eq"]   # combustion + process CO2
    if gxets > co2_scope * 1.05:
        log.warning(f"  [WARN] GX-ETS ({gxets:.1f} Mt) exceeds total CO2 "
                    f"({co2_scope:.1f} Mt) — review non-CO2 GHG scope assumption.")
    else:
        log.info(f"  [PASS] GX-ETS ({gxets:.1f} Mt CO2eq) <= total CO2 "
                 f"({co2_scope:.1f} Mt) — CO2-only scope assumption consistent.")

    # V4: sub-national plausibility
    sub = (TOKYO_CAT_COVERED_KTCO2 + SAITAMA_ETS_COVERED_KTCO2) / 1_000
    log.info(f"  [INFO] Sub-national combined: {sub:.2f} Mt = {sub/nat*100:.2f}% of national")

    log.info("--- END VALIDATION ---")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log.info("=== 01_clean.py START ===")

    gio_summary   = extract_gio_summary(2023)
    annex_df      = extract_gio_annex_sectors(2023)
    sector_detail = extract_gio_co2_sector_detail(2023)
    instrument_df = build_instrument_table(gio_summary)

    validate(gio_summary, annex_df)

    # Write outputs
    pd.DataFrame([gio_summary]).to_csv(PROC / "gio_summary_2023.csv", index=False)
    annex_df.to_csv(PROC / "gio_annex_sectors_2023.csv", index=False)
    sector_detail.to_csv(PROC / "gio_co2_sector_detail_2023.csv", index=False)
    instrument_df.to_csv(PROC / "instrument_parameters.csv", index=False)
    log.info("Wrote: gio_summary_2023.csv, gio_annex_sectors_2023.csv, "
             "gio_co2_sector_detail_2023.csv, instrument_parameters.csv")

    nat = gio_summary["total_excl_lulucf_mtco2eq"]
    log.info("=== KEY FIGURES (CY2023) ===")
    log.info(f"  National GHG (excl.LULUCF, incl.indirect CO2) : {nat:.1f} Mt CO2eq")
    log.info(f"  1.A Fuel Combustion CO2 (carbon tax scope)     : {gio_summary['co2_energy_mtco2']:.1f} Mt CO2")
    log.info(f"  Process CO2 (IPPU, outside carbon tax)         : {gio_summary['co2_nonenergy_mtco2']:.1f} Mt CO2")
    log.info(f"  GX-ETS implied coverage (60% x national)       : {nat*0.60:.1f} Mt CO2eq")
    log.info(f"  Tokyo CaT (FY2023 proxy)                        : {TOKYO_CAT_COVERED_KTCO2/1000:.3f} Mt CO2")
    log.info(f"  Saitama ETS (FY2022 proxy)                      : {SAITAMA_ETS_COVERED_KTCO2/1000:.3f} Mt CO2")
    log.info("=== 01_clean.py COMPLETE ===")


if __name__ == "__main__":
    main()
