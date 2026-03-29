# carbon-overlap-japan

**Carbon Pricing Coverage Overlap Analysis — Japan Case**

Part of the World Bank Climate Change Group working analysis for the
*State & Trends of Carbon Pricing* publication.

## Case Summary

**Instruments:**
- Japan Carbon Tax (Kankyo-zei) — national upstream combustion levy
- Japan ETS / GX-ETS — national facility-level ETS (implemented phase)
- Tokyo Metropolitan Cap-and-Trade Programme (Tokyo CaT)
- Saitama Target-Setting ETS (Saitama ETS)

**Reference year:** Calendar year 2023
(Tokyo CaT: FY2023 proxy; Saitama ETS: FY2022 proxy — see data_sources.md)

## Estimation Tiers

| Pair | Tier | Rationale |
|---|---|---|
| Carbon Tax × Tokyo CaT | Tier 2 | Both combustion CO2 only → definitional 100% overlap |
| Carbon Tax × Saitama ETS | Tier 2 | Same |
| Carbon Tax × GX-ETS | Tier 2/3 | GX-ETS total minus process CO2 component |
| GX-ETS × Tokyo CaT | Tier 3 | Log-normal facility size distribution |
| GX-ETS × Saitama ETS | Tier 3 | Log-normal facility size distribution |
| Tokyo CaT × Saitama ETS | 0 (geographic) | Different prefectures |

## Key Results (CY2023)

| Instrument | Covered (Mt CO2eq) | % National GHG |
|---|---|---|
| Japan Carbon Tax | 921.7 | 86.1% |
| GX-ETS | 642.6 | 60.0% |
| Tokyo CaT | 11.32 | 1.1% |
| Saitama ETS | 6.30 | 0.6% |
| **Deduplicated total** | **~943 Mt** (range: TBD) | **~88%** |

Detailed overlap estimates and uncertainty ranges: `outputs/tables/japan_overlap_matrix.csv`

## Repo Structure

```
carbon-overlap-japan/
├── data/
│   ├── raw/                # source files — never modified
│   │   ├── L5-7gas_2025_gioweb_1_0.xlsx   (GIO UNFCCC submission 2025)
│   │   └── IEA_japan.xlsx                  (IEA energy statistics)
│   └── processed/          # cleaned outputs from 01_clean.py
├── scripts/
│   ├── 01_clean.py         # data cleaning, validation, processed data
│   ├── 02_estimate.py      # overlap estimation logic
│   └── 03_outputs.py       # tables and publication-quality figures
├── outputs/
│   ├── tables/             # CSV tables
│   └── figures/            # PNG figures (180 dpi)
├── docs/
│   └── data_sources.md     # full source provenance and analytical decisions
├── README.md
└── requirements.txt
```

## Running the Scripts

```bash
cd carbon-overlap-japan
pip install -r requirements.txt

python scripts/01_clean.py   # produces data/processed/*.csv
python scripts/02_estimate.py # produces overlap_results.csv, dedup_total.csv
python scripts/03_outputs.py  # produces outputs/tables/ and outputs/figures/
```

## Key Assumptions

1. **GX-ETS gas scope:** CO2 only (combustion + process CO2). No non-CO2 GHGs.
2. **Tokyo CaT / Saitama ETS scope:** CO2 from energy combustion only.
   → Carbon Tax overlap = 100% by construction.
3. **Carbon Tax exemptions:** None beyond international bunkers.
4. **GX-ETS denominator:** National GHG excl. LULUCF, incl. indirect CO2 = 1,070.9 Mt CO2eq (CY2023).
5. **Process CO2 in GX-ETS:** 80–100% of national IPPU process CO2 (2.A+2.B+2.C) attributed
   to GX-ETS-eligible facilities (point: 90%).
6. **Log-normal sigma:** 1.2 (central), range 0.9–1.5 for Tier 3 pairs.

## Limitations

- No facility-level GX-ETS registry data available → Tier 3 for GX-ETS × sub-national pairs
- Tokyo CaT: FY2023 ≠ CY2023 (±1 quarter mismatch)
- Saitama ETS: FY2022 ≠ CY2023 (±3 quarter mismatch; FY2023 unpublished)
- GX-ETS 60% figure has no prefecture-level breakdown

## Status

In progress — estimation complete; pending Ozgur review before methodology note formalisation.
