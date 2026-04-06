# Japan Carbon Pricing Coverage Overlap Analysis

Tier 2/3 overlap analysis of four carbon pricing instruments in Japan, for the World Bank *State & Trends of Carbon Pricing* publication.

**Instruments:** Japan Carbon Tax (Kankyo-zei), Japan ETS (GX-ETS), Tokyo Metropolitan Cap-and-Trade (Tokyo CaT), Saitama Target-Setting ETS.

**Reference year:** Calendar year 2023.

---

## Instruments

| Instrument | Type | Scope | Threshold | Coverage (Mt CO2eq) | Start Year |
|---|---|---|---|---|---|
| Japan Carbon Tax | Upstream tax | National; CO2 from fossil fuel combustion | None (levied on fuel sales) | 921.7 | 2012 |
| Japan ETS (GX-ETS) | ETS | National; CO2 (combustion + process) from large facilities | >= 100,000 tCO2/yr direct | 642.6 | 2026 (binding phase) |
| Tokyo Cap-and-Trade | ETS | Tokyo Metro; CO2 from energy combustion at large facilities | >= 1,500 kL crude oil eq / 3-yr avg | 11.3 | 2010 |
| Saitama ETS | ETS | Saitama Prefecture; CO2 from energy combustion at large facilities | >= 1,500 kL crude oil eq / 3-yr avg | 6.3 | 2011 |

## Methodology

### Estimation approach

Coverage overlaps are estimated for all six instrument pairs. Three estimation tiers are used depending on data availability:

| Pair | Tier | Method |
|---|---|---|
| Carbon Tax x Tokyo CaT | Tier 2 | Definitional: both cover combustion CO2 only; overlap = 100% of subnational coverage |
| Carbon Tax x Saitama ETS | Tier 2 | Same as above |
| Carbon Tax x GX-ETS | Tier 2/3 | GX-ETS total minus process CO2 component (estimated from GIO IPPU sectors 2.A+2.B+2.C) |
| GX-ETS x Tokyo CaT | Tier 3 | Log-normal facility size distribution; upper-tail integration above 100k tCO2 threshold |
| GX-ETS x Saitama ETS | Tier 3 | Same log-normal method |
| Tokyo CaT x Saitama ETS | 0 | Different prefectures; no geographic overlap |

### Data matching logic

- National GHG totals and sectoral breakdowns from the GIO 2025 UNFCCC submission (AR5 GWPs).
- Carbon tax base = IPCC category 1.A Fuel Combustion CO2 from the GIO inventory.
- GX-ETS coverage = 60% of national GHG total excl. LULUCF (METI January 2026).
- Subnational ETS coverage from programme compliance reports (Tokyo FY2023, Saitama FY2022).

### Overlap computation

Pairwise overlaps are combined using inclusion-exclusion. The carbon tax is a superset of all combustion CO2, so:

```
Deduplicated = Carbon Tax + (GX-ETS - CT intersection GX) + (Tokyo - GX intersection Tokyo) + (Saitama - GX intersection Saitama)
```

Three-way overlap (CT intersection GX intersection Tokyo) collapses to GX intersection Tokyo because the carbon tax already contains all combustion CO2.

### Uncertainty

- Tier 2 pairs: 2% lower bound buffer for boundary/statistical discrepancy effects.
- Tier 2/3 (CT x GX-ETS): process CO2 attribution range 80-100% (point: 90%) of national IPPU to GX-ETS facilities.
- Tier 3 pairs: log-normal sigma = 1.2 central, range 0.9-1.5.

## Results

### Deduplicated coverage

| Item | Covered (Mt CO2eq) | Share of National GHG (%) |
|---|---|---|
| Japan Carbon Tax | 921.7 | 86.1 |
| Japan ETS (GX-ETS) | 642.6 | 60.0 |
| Tokyo Cap-and-Trade | 11.3 | 1.1 |
| Saitama ETS | 6.3 | 0.6 |
| **Deduplicated total** | **970.7** [967.2 - 974.3] | **90.6** [90.3 - 91.0] |

National GHG total (excl. LULUCF, incl. indirect CO2): 1,070.9 Mt CO2eq (CY2023).

### Overlap matrix (point estimates, Mt CO2eq)

| | Carbon Tax | GX-ETS | Tokyo CaT | Saitama ETS |
|---|---|---|---|---|
| **Carbon Tax** | -- | 611.0 | 11.3 | 6.3 |
| **GX-ETS** | 611.0 | -- | 0.1 | 0.1 |
| **Tokyo CaT** | 11.3 | 0.1 | -- | 0.0 |
| **Saitama ETS** | 6.3 | 0.1 | 0.0 | -- |

Full results with uncertainty ranges: `outputs/tables/japan_overlap_matrix.csv`

## Key Assumptions

1. **GX-ETS treated as implemented (binding phase)** for this analysis, per project instructions.
2. **GX-ETS gas scope:** CO2 only (combustion + process CO2). No non-CO2 GHGs included.
3. **GX-ETS coverage fraction:** 60% of national GHG total excl. LULUCF, incl. indirect CO2 (METI Jan 2026).
4. **Tokyo CaT and Saitama ETS gas scope:** CO2 from energy combustion only. This means carbon tax overlap = 100% by construction.
5. **Carbon tax exemptions:** None beyond international bunkers (confirmed).
6. **Process CO2 in GX-ETS:** 80-100% of national IPPU process CO2 (sectors 2.A+2.B+2.C = 35,050 kt) attributed to GX-ETS-eligible facilities. Point estimate: 90%.
7. **Log-normal sigma:** 1.2 central estimate for facility size dispersion; range 0.9-1.5.
8. **Fiscal year proxies:** Tokyo CaT FY2023 (Apr 2023 - Mar 2024) and Saitama ETS FY2022 (Apr 2022 - Mar 2023) used as CY2023 proxies.

## Known Limitations

- **No facility-level GX-ETS registry data** available, requiring Tier 3 (log-normal) estimation for GX-ETS x subnational pairs.
- **Tokyo CaT fiscal year mismatch:** FY2023 != CY2023 (+/-1 quarter).
- **Saitama ETS fiscal year mismatch:** FY2022 != CY2023 (+/-3 quarters; FY2023 data not published). Wider uncertainty applies.
- **GX-ETS 60% figure** has no prefecture-level breakdown, preventing direct validation of subnational overlaps.
- **Log-normal assumption** for facility size distribution is a modelling choice. The non-monotonic behavior of the emission share with respect to sigma (share peaks at sigma ~1.2, then declines at higher sigma due to more mass shifting below the lower truncation) means that the low/high range bounds may not correspond intuitively to low/high sigma.

## Data Sources

| Source | File | Description |
|---|---|---|
| GIO 2025 UNFCCC submission | `L5-7gas_2025_gioweb_1_0.xlsx` | Japan GHG inventory, AR5 GWPs, CY2023 |
| IEA Energy Statistics | `IEA_japan.xlsx` | Cross-validation of combustion CO2 totals |
| Tokyo Metro Gov | (hardcoded constants) | FY2023 compliance report: 11,320 kt CO2, ~1,200 facilities |
| Saitama Prefecture | (hardcoded constants) | FY2022 annual report: 6,300 kt CO2, 564 facilities |
| METI GX-ETS Working Group | (hardcoded constants) | January 2026: 60% coverage, 100k tCO2 threshold |
| 006_gijiroku.pdf | Reference document | GX-ETS deliberation minutes |

See `docs/data_sources.md` for full provenance and access dates.

## Repo Structure

```
japan-cpi-overlap/
├── data/
│   ├── raw/                              # source files, never modified
│   │   ├── L5-7gas_2025_gioweb_1_0.xlsx  # GIO UNFCCC 2025
│   │   ├── IEA_japan.xlsx                # IEA energy statistics
│   │   └── 006_gijiroku.pdf             # GX-ETS deliberation minutes
│   └── processed/                        # cleaned outputs from 01_clean.py
├── scripts/
│   ├── 01_clean.py                       # data ingestion, validation
│   ├── 02_estimate.py                    # overlap estimation
│   └── 03_outputs.py                     # tables and figures
├── outputs/
│   ├── tables/                           # CSV summary tables
│   └── figures/                          # PNG (300 dpi) and SVG figures
├── docs/
│   └── data_sources.md                   # full source provenance
├── README.md
└── requirements.txt
```

## How to Run

```bash
pip install -r requirements.txt

python scripts/01_clean.py    # ingests raw data, validates, writes data/processed/
python scripts/02_estimate.py # estimates all pairwise overlaps, writes overlap_results.csv
python scripts/03_outputs.py  # produces final tables and publication-quality figures
```

Scripts must be run in order (02 depends on 01 outputs; 03 depends on 02 outputs).
