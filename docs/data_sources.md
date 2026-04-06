# Data Sources — Japan Carbon Pricing Overlap Case

Last updated: 2026-03-12

## Reference Year
**Calendar year 2023.** See fiscal year proxy notes below.

---

## Source 1: Japan GHG Inventory (GIO, 2025 UNFCCC Submission)

| Field | Value |
|---|---|
| File | `L5-7gas_2025_gioweb_1_0.xlsx` |
| Publisher | Greenhouse Gas Inventory Office (GIO), National Institute for Environmental Studies (NIES) |
| Submitted to | UNFCCC, 2025 reporting cycle |
| GWP basis | AR5 (IPCC Fifth Assessment Report) |
| Sheets used | `1.Summary`, `2.CO2-sector`, `14.【Annex】UN-GHGs` |
| Access date | 2026-03-12 |
| URL | https://www.nies.go.jp/gio/en/ghgdata/index.html |

**Key figures extracted (CY2023):**
- National GHG total excl. LULUCF, incl. indirect CO2: **1,070,939 kt CO2eq = 1,070.9 Mt CO2eq**
- Energy-related CO2 (1.A Fuel Combustion): **921,710 kt CO2 = 921.7 Mt CO2**
- Non-energy CO2 (IPPU process): **67,006 kt CO2 = 67.0 Mt CO2**
- Process CO2 detail (2.A Mineral + 2.B Chemical + 2.C Metal): **35,050 kt CO2** (used for CT×GX-ETS overlap)
- International bunkers (excl. from national total): 36,714 kt CO2

**Sheets and rows used:**
- `1.Summary` rows 4–14, col 59 (= CY2023): national GHG by gas
- `2.CO2-sector` row 4 onward, col 59: CO2 by supply-side sector before electricity allocation
- `14.Annex` rows 6–165, col 59: IPCC-category breakdown in kt CO2eq

---

## Source 2: IEA Energy Statistics Japan

| Field | Value |
|---|---|
| File | `IEA_japan.xlsx` |
| Publisher | International Energy Agency |
| Used for | Cross-validation of combustion CO2 sectoral totals |
| Note | IEA allocates power sector CO2 to consuming sectors (demand-side view). No standalone power row. Used as auxiliary cross-check only; primary figures from GIO. |
| Access date | 2026-03-12 |

---

## Source 3: Japan Carbon Tax (Kankyo-zei)

| Field | Value |
|---|---|
| Coverage | National; upstream levy on fossil fuel imports/sales |
| Gas scope | CO2 from combustion only |
| Threshold | None — applied at point of fuel sale (petroleum distributors, gas utilities, etc.) |
| Exemptions | International aviation and marine bunkers (structural; not a statutory exemption) |
| Covered emissions | 921.7 Mt CO2 (= 1.A Fuel Combustion from GIO) |
| Reference period | CY2023 |
| Sources | Japan Tax Act (Energy tax law); GIO inventory |

**Note on exemptions:** Ozgur confirmed (2026-03-12) there are no statutory exemptions beyond international bunkers.

---

## Source 4: Japan ETS (GX-ETS, Implemented Phase)

| Field | Value |
|---|---|
| Coverage | National; large facilities with direct CO2 ≥ 100,000 tCO2/yr |
| Gas scope | CO2 only (combustion + process CO2 from business activities) |
| Threshold | 100,000 tCO2/yr direct emissions |
| Covered fraction | 60% of national GHG total (excl. LULUCF, incl. indirect CO2) |
| Covered emissions (derived) | 642.6 Mt CO2eq (= 60% × 1,070.9 Mt) |
| Reference period | CY2023 (phase treated as implemented/binding) |
| Source | METI GX-ETS Working Group documentation, January 2026 |

**Note:** GX-ETS is treated as implemented (binding) phase for this analysis, per project instructions. No prefecture-level breakdown of GX-ETS covered emissions is publicly available.

**Note on denominator:** The 60% fraction applies to the national GHG total excl. LULUCF, incl. indirect CO2 (confirmed by Ozgur, 2026-03-12). The denominator is **not** energy-related CO2 only.

---

## Source 5: Tokyo Metropolitan Cap-and-Trade Programme (Tokyo CaT)

| Field | Value |
|---|---|
| Coverage | Tokyo Metropolitan area large facilities |
| Gas scope | CO2 from energy combustion only (confirmed by Ozgur, 2026-03-12) |
| Threshold | ≥ 1,500 kL crude oil equivalent per 3-year average |
| Covered emissions | **11,320 kt CO2 (= 11.32 Mt CO2)** — FY2023 |
| Facility count | ~1,200 facilities (FY2023) |
| Reference period | **FY2023 (Apr 2023–Mar 2024) used as CY2023 proxy** |
| Source | Tokyo Metropolitan Government, Cap-and-Trade FY2023 compliance report (公表値) |

**[LIMITATION — Fiscal year proxy]**
FY2023 (Apr 2023–Mar 2024) was used as the CY2023 proxy because no calendar-year figure is available. This introduces a ±1 quarter mismatch (9 months of CY2023 overlap). The quantitative effect is likely small (<2%) given stable annual emissions trends, but should be flagged in any publication.

---

## Source 6: Saitama Prefecture Target-Setting ETS (Saitama ETS)

| Field | Value |
|---|---|
| Coverage | Saitama Prefecture large facilities |
| Gas scope | CO2 from energy combustion only (confirmed by Ozgur, 2026-03-12) |
| Threshold | ≥ 1,500 kL crude oil equivalent per 3-year average |
| Covered emissions | **6,300 kt CO2 (= 6.3 Mt CO2)** — FY2022 |
| Facility count | 564 facilities (FY2023 registry) |
| Reference period | **FY2022 (Apr 2022–Mar 2023) used as CY2023 proxy** |
| Source | Saitama Prefecture, Target-setting ETS FY2022 annual report |

**[LIMITATION — Fiscal year proxy]**
FY2023 data for Saitama ETS was not published at time of analysis. FY2022 is used as the CY2023 proxy, creating a ±3 quarter mismatch. This is a wider gap than for Tokyo CaT and should be presented with wider uncertainty bounds in any publication. If FY2023 Saitama data becomes available, the Saitama overlap estimates should be re-run.

---

## Confirmed Analytical Decisions (Ozgur, 2026-03-12)

| Decision | Value |
|---|---|
| Reference year | Calendar year 2023 |
| GX-ETS denominator | National GHG total excl. LULUCF, incl. indirect CO2 |
| GX-ETS gas scope | CO2 only (combustion + process) |
| Tokyo/Saitama gas scope | CO2 energy combustion only → carbon tax overlap = 100% by construction |
| Japan Carbon Tax exemptions | No exemptions beyond international bunkers |
| Fiscal year proxy | FY2023 for Tokyo CaT; FY2022 for Saitama ETS |
| GX-ETS phase | Implemented (binding) — not voluntary |
