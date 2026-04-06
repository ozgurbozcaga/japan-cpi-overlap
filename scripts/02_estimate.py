"""
==============================================================================
Carbon Pricing Coverage Overlap Analysis — Japan Case
Script:  02_estimate.py
Purpose: Estimate pairwise coverage overlaps for all four instruments.
         Reads from data/processed/. Outputs structured results to
         data/processed/overlap_results.csv.
==============================================================================
Case:       Japan Carbon Tax × GX-ETS × Tokyo CaT × Saitama ETS
Reference year: CY2023 (see 01_clean.py for fiscal-year proxy limitations)

Overlap pairs estimated (5 pairs):
  Pair 1: Carbon Tax × Tokyo CaT          — Tier 2 (near-100% definitional)
  Pair 2: Carbon Tax × Saitama ETS        — Tier 2 (same)
  Pair 3: Carbon Tax × GX-ETS             — Tier 2/3 (process CO2 exclusion)
  Pair 4: GX-ETS × Tokyo CaT             — Tier 3 (log-normal distribution)
  Pair 5: GX-ETS × Saitama ETS           — Tier 3 (log-normal distribution)
  (Tokyo CaT × Saitama ETS = 0 by geography — different prefectures)

Higher-order overlap:
  Carbon Tax ∩ GX-ETS ∩ Tokyo CaT ≈ GX-ETS ∩ Tokyo CaT
  (Because carbon tax covers essentially all combustion CO2 in both,
   the three-way overlap collapses to the GX-ETS × sub-national overlap.)

Methodology notes:
  Pairs 1 & 2 (Carbon Tax × sub-national ETSs):
    Both Tokyo CaT and Saitama ETS regulate CO2 from energy combustion only.
    The carbon tax is also combustion-only (upstream). Therefore 100% of
    sub-national ETS emissions are structurally within the carbon tax base.
    Point estimate = 100%; lower bound = 98% (small estimation buffer for
    boundary/statistical discrepancy effects); upper bound = 100%.

  Pair 3 (Carbon Tax × GX-ETS):
    GX-ETS covers combustion CO2 + process CO2 from large facilities.
    Carbon tax covers combustion CO2 only. Overlap = GX-ETS total minus the
    process CO2 component of GX-ETS-covered facilities.
    Process CO2 within GX-ETS sectors is estimated from the GIO Annex
    (2.A Mineral Industry + 2.B Chemical Industry + 2.C Metal Industry).
    Upper bound: assumes all national IPPU process CO2 is in GX-ETS facilities
      (these sectors are dominated by large facilities above the 100kt threshold).
    Lower bound: assumes 80% of national IPPU process CO2 is GX-ETS-eligible
      (modest share going to sub-threshold facilities).
    The resulting process CO2 within GX-ETS is subtracted from GX-ETS total
    to yield the combustion CO2 overlap with the carbon tax.

  Pairs 4 & 5 (GX-ETS × sub-national ETSs — Tier 3 log-normal):
    GX-ETS threshold (100,000 tCO2/yr) >> sub-national threshold (~3,000 tCO2/yr).
    Therefore GX-ETS-eligible facilities are a subset of sub-national ETS
    facilities (the upper tail of the sub-national facility distribution).
    Method:
      (a) Fit log-normal distribution to sub-national programme:
          - n    = number of facilities
          - mean = total covered emissions / n (mean facility size)
          - The threshold defines the lower truncation point
      (b) Estimate distribution parameters mu, sigma from mean and threshold
          using moment-matching under truncated log-normal assumption
      (c) Compute share of emissions above GX-ETS threshold by integrating
          the upper tail of the size-weighted distribution
      (d) Apply that share to the sub-national total to get point estimate
      (e) Vary sigma (+/- 0.3) for low/high range
    Key parameter assumption: sigma (log-scale std dev) = 1.2 as central estimate,
    reflecting typical industrial facility size dispersion (empirically consistent
    with Tokyo CaT and Saitama ETS observed facility counts and totals).
==============================================================================
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats, optimize

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
REPO = Path(__file__).resolve().parents[1]
PROC = REPO / "data" / "processed"

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Log-normal distribution utilities
# ---------------------------------------------------------------------------

def lognorm_emission_share_above_threshold(mu: float, sigma: float,
                                            threshold: float,
                                            lower_truncation: float) -> float:
    """
    For a log-normal facility size distribution with parameters (mu, sigma),
    compute the fraction of *total emissions* (sum of sizes) attributable to
    facilities above `threshold`, given that the distribution is left-truncated
    at `lower_truncation`.

    The emission-weighted share above T in a log-normal is:
        E[X | X > T] * P(X > T) / E[X | X > lower_trunc] * P(X > lower_trunc)

    For log-normal LN(mu, sigma):
        E[X; X > T] = exp(mu + sigma^2/2) * Phi((mu + sigma^2 - ln T) / sigma)
    where Phi is the standard normal CDF.
    """
    mu2 = mu + sigma ** 2  # shifted mean for size-weighting

    def phi_above(t):
        return stats.norm.sf((np.log(t) - mu2) / sigma)

    numerator   = np.exp(mu2) * phi_above(threshold)
    denominator = np.exp(mu2) * phi_above(lower_truncation)

    if denominator <= 0:
        return 0.0
    return numerator / denominator


def fit_lognormal_from_mean_and_threshold(mean_size: float,
                                           lower_threshold: float,
                                           sigma_guess: float = 1.2) -> tuple:
    """
    Given the observed mean facility size (total / n) from a truncated
    log-normal distribution with known lower truncation point, estimate mu.

    E[X | X > L] = exp(mu + sigma^2/2) * sf((mu + sigma^2 - ln L)/sigma)
                   / sf((mu - ln L)/sigma)

    We fix sigma and solve for mu numerically.

    Returns (mu, sigma).
    """
    sigma = sigma_guess

    def residual(mu_val):
        mu2 = mu_val + sigma ** 2
        sf_num = stats.norm.sf((np.log(lower_threshold) - mu2) / sigma)
        sf_den = stats.norm.sf((np.log(lower_threshold) - mu_val) / sigma)
        if sf_den <= 0:
            return 1e10
        trunc_mean = np.exp(mu2) * sf_num / sf_den
        return trunc_mean - mean_size

    # Search in a reasonable range
    try:
        mu_est = optimize.brentq(residual,
                                  np.log(lower_threshold) - 5,
                                  np.log(lower_threshold) + 15)
    except ValueError:
        # Fallback: use log of mean as starting point
        mu_est = np.log(mean_size) - sigma ** 2 / 2
        log.warning("  brentq failed; using moment approximation for mu.")

    return mu_est, sigma


# ---------------------------------------------------------------------------
# Pair estimation functions
# ---------------------------------------------------------------------------

def estimate_carbon_tax_x_subnational(instrument_name: str,
                                       covered_ktco2: float,
                                       national_ghg_mt: float) -> dict:
    """
    Pairs 1 & 2: Carbon Tax × Tokyo CaT / Saitama ETS.
    Both sub-national schemes cover CO2 from energy combustion only.
    Carbon tax also covers combustion CO2 only (upstream).
    Overlap is definitionally 100% of sub-national covered emissions.
    """
    point = covered_ktco2          # kt CO2
    low   = covered_ktco2 * 0.98  # 2% lower bound for boundary effects
    high  = covered_ktco2 * 1.00  # 100% upper bound

    return {
        "pair":             f"Carbon Tax x {instrument_name}",
        "instrument_a":     "Japan Carbon Tax",
        "instrument_b":     instrument_name,
        "tier":             "Tier 2",
        "method":           "Definitional: both instruments cover combustion CO2 only",
        "overlap_ktco2eq_point": point,
        "overlap_ktco2eq_low":   low,
        "overlap_ktco2eq_high":  high,
        "overlap_mtco2eq_point": point / 1_000,
        "overlap_mtco2eq_low":   low  / 1_000,
        "overlap_mtco2eq_high":  high / 1_000,
        "overlap_share_of_smaller_point": 1.00,
        "overlap_share_of_smaller_low":   0.98,
        "overlap_share_of_smaller_high":  1.00,
        "notes": (
            "Sub-national scheme regulates CO2 from energy combustion only (confirmed). "
            "Carbon tax is upstream combustion-only levy. Overlap = 100% of sub-national "
            "covered emissions by construction. 2% lower bound preserves uncertainty budget."
        ),
    }


def estimate_carbon_tax_x_gxets(gio_summary: dict,
                                  annex_df: pd.DataFrame) -> dict:
    """
    Pair 3: Carbon Tax × GX-ETS.
    Carbon tax = combustion CO2. GX-ETS = combustion + process CO2.
    Overlap = GX-ETS covered emissions minus process CO2 within GX-ETS scope.
    """
    national_mt   = gio_summary["total_excl_lulucf_mtco2eq"]
    gxets_total   = national_mt * 0.60  # Mt CO2eq

    # National process CO2 from GIO Annex (2.A + 2.B + 2.C sectors)
    # These sectors are dominated by large facilities above GX-ETS threshold.
    ippu_sectors_kt = {}
    target_sectors = {
        "2.A. Mineral Industry":       "mineral_industry",
        "2.B. Chemical Industry":      "chemical_industry",
        "2.C. Metal Industry":         "metal_industry",
        "2.D. Non-energy Products from Fuels and Solvent Use": "nonenergy_fuels",
    }
    for label, key in target_sectors.items():
        row = annex_df[annex_df["sector_label"] == label]
        if not row.empty:
            ippu_sectors_kt[key] = row.iloc[0]["kt_co2eq"]
        else:
            ippu_sectors_kt[key] = np.nan
            log.warning(f"  Sector not found in Annex: {label}")

    # Total process CO2 eligible for GX-ETS (national IPPU 2.A + 2.B + 2.C)
    # Excludes 2.D (non-energy product uses, non-combustion non-process), 2.H (carbonated gas)
    process_co2_national_kt = sum(
        v for k, v in ippu_sectors_kt.items()
        if k in ("mineral_industry", "chemical_industry", "metal_industry")
        and not np.isnan(v)
    )

    # Upper bound: 100% of national process CO2 is in GX-ETS-eligible facilities
    # (plausible: cement, iron/steel, chemicals are all large-scale industries)
    process_in_gxets_high_kt = process_co2_national_kt

    # Lower bound: 80% of national process CO2 is GX-ETS-eligible
    # (allows for smaller sub-threshold facilities, SME chemical plants, etc.)
    process_in_gxets_low_kt  = process_co2_national_kt * 0.80

    # Point estimate: 90%
    process_in_gxets_point_kt = process_co2_national_kt * 0.90

    # Overlap = GX-ETS total - process CO2 component
    # (units: Mt; process CO2 is CO2 only, consistent with GX-ETS CO2 scope)
    gxets_total_kt = gxets_total * 1_000

    overlap_point = gxets_total_kt - process_in_gxets_point_kt
    overlap_low   = gxets_total_kt - process_in_gxets_high_kt   # more process → less overlap
    overlap_high  = gxets_total_kt - process_in_gxets_low_kt    # less process → more overlap

    log.info(f"  Pair 3 — Carbon Tax x GX-ETS:")
    log.info(f"    GX-ETS total          : {gxets_total_kt:,.0f} kt CO2eq")
    log.info(f"    Process CO2 national  : {process_co2_national_kt:,.0f} kt CO2")
    log.info(f"    In GX-ETS (point 90%) : {process_in_gxets_point_kt:,.0f} kt CO2")
    log.info(f"    Overlap point         : {overlap_point:,.0f} kt CO2")
    log.info(f"    Overlap range         : [{overlap_low:,.0f}, {overlap_high:,.0f}] kt CO2")

    return {
        "pair":             "Carbon Tax x GX-ETS",
        "instrument_a":     "Japan Carbon Tax",
        "instrument_b":     "Japan ETS (GX-ETS)",
        "tier":             "Tier 2/3",
        "method":           "GX-ETS total minus process CO2 component (GIO Annex 2.A+2.B+2.C)",
        "overlap_ktco2eq_point": overlap_point,
        "overlap_ktco2eq_low":   overlap_low,
        "overlap_ktco2eq_high":  overlap_high,
        "overlap_mtco2eq_point": overlap_point / 1_000,
        "overlap_mtco2eq_low":   overlap_low   / 1_000,
        "overlap_mtco2eq_high":  overlap_high  / 1_000,
        "overlap_share_of_smaller_point": overlap_point / gxets_total_kt,
        "overlap_share_of_smaller_low":   overlap_low   / gxets_total_kt,
        "overlap_share_of_smaller_high":  overlap_high  / gxets_total_kt,
        "process_co2_national_kt":       process_co2_national_kt,
        "process_in_gxets_share_point":  0.90,
        "process_in_gxets_share_range":  "0.80 – 1.00",
        "notes": (
            f"Process CO2 (2.A+2.B+2.C) national = {process_co2_national_kt:,.0f} kt CO2. "
            "Point: 90% attributed to GX-ETS-eligible facilities. "
            "Range: 80-100%. Cement (20,756 kt), Steel IPPU (~5,028 kt), "
            "Chemical (3,183 kt) dominate. All are large-scale industries. "
            "Overlap expressed as fraction of GX-ETS total."
        ),
    }


def estimate_gxets_x_subnational(instrument_name: str,
                                   covered_ktco2: float,
                                   n_facilities: int,
                                   lower_threshold_kl: float,
                                   national_ghg_mt: float,
                                   sigma_central: float = 1.2,
                                   sigma_delta: float = 0.3) -> dict:
    """
    Pairs 4 & 5: GX-ETS × Tokyo CaT or Saitama ETS.
    Tier 3: Log-normal distribution estimation.

    GX-ETS threshold (100,000 tCO2/yr) >> sub-national threshold (~3,000 tCO2/yr).
    The fraction of sub-national covered emissions attributable to facilities
    above the GX-ETS threshold is estimated by fitting a log-normal to the
    sub-national facility population and integrating the upper tail.

    Entry conversion:
    Sub-national threshold is in kL crude oil equivalent (per 3-year average).
    1 kL crude oil ≈ 2.32 tCO2 (standard Japanese conversion; GHG inventory basis).
    1,500 kL / 3 years = 500 kL/year ≈ 1,160 tCO2/year minimum threshold.
    The effective lower bound of the covered population is approximately
    500 kL/yr * 2.32 tCO2/kL = ~1,160 tCO2/facility/year.
    (Note: threshold is energy use, not emissions; actual CO2 threshold depends
    on fuel mix. We use 1,160 tCO2/yr as the effective lower truncation point.)
    """
    # Implied mean facility size (kt CO2/facility/year)
    mean_size_ktco2 = covered_ktco2 / n_facilities          # kt CO2
    mean_size_tco2  = mean_size_ktco2 * 1_000               # tCO2

    # Effective lower truncation point (tCO2/yr)
    # 1,500 kL crude oil equivalent over 3 years = 500 kL/yr
    # 1 kL crude oil ~= 2.32 tCO2 (Japanese standard conversion factor)
    KL_TO_TCO2 = 2.32
    lower_trunc_tco2 = (lower_threshold_kl / 3) * KL_TO_TCO2  # ~1,160 tCO2/yr

    gxets_threshold_tco2 = 100_000  # tCO2/yr

    log.info(f"  Log-normal fit for {instrument_name}:")
    log.info(f"    n_facilities    = {n_facilities}")
    log.info(f"    covered total   = {covered_ktco2:,.1f} kt CO2")
    log.info(f"    mean size       = {mean_size_tco2:,.0f} tCO2/facility")
    log.info(f"    lower trunc     = {lower_trunc_tco2:,.0f} tCO2/facility")
    log.info(f"    GX-ETS thresh   = {gxets_threshold_tco2:,} tCO2/facility")

    estimates = {}
    for label, sigma in [("low",   sigma_central - sigma_delta),
                          ("point", sigma_central),
                          ("high",  sigma_central + sigma_delta)]:
        mu, s = fit_lognormal_from_mean_and_threshold(
            mean_size_tco2, lower_trunc_tco2, sigma_guess=sigma)
        share = lognorm_emission_share_above_threshold(
            mu, s, gxets_threshold_tco2, lower_trunc_tco2)
        overlap_kt = covered_ktco2 * share
        log.info(f"    sigma={s:.2f}  mu={mu:.3f}  share_above_100k={share:.3f}  "
                 f"overlap={overlap_kt:,.1f} kt CO2")
        estimates[label] = {
            "sigma": s, "mu": mu, "share": share, "overlap_kt": overlap_kt
        }

    # Note: for this pair, lower sigma = more mass in tails (higher share above 100k)
    # so low/high correspondence may be reversed — we order by overlap size.
    overlap_values = sorted([e["overlap_kt"] for e in estimates.values()])
    overlap_low, overlap_point, overlap_high = (
        estimates["low"]["overlap_kt"],
        estimates["point"]["overlap_kt"],
        estimates["high"]["overlap_kt"],
    )
    # Re-assign min/max
    overlap_range = [estimates["low"]["overlap_kt"],
                     estimates["point"]["overlap_kt"],
                     estimates["high"]["overlap_kt"]]
    overlap_low_out  = min(overlap_range)
    overlap_high_out = max(overlap_range)

    return {
        "pair":             f"GX-ETS x {instrument_name}",
        "instrument_a":     "Japan ETS (GX-ETS)",
        "instrument_b":     instrument_name,
        "tier":             "Tier 3",
        "method":           "Log-normal facility size distribution; upper-tail integration",
        "overlap_ktco2eq_point": overlap_point,
        "overlap_ktco2eq_low":   overlap_low_out,
        "overlap_ktco2eq_high":  overlap_high_out,
        "overlap_mtco2eq_point": overlap_point  / 1_000,
        "overlap_mtco2eq_low":   overlap_low_out / 1_000,
        "overlap_mtco2eq_high":  overlap_high_out / 1_000,
        "overlap_share_of_smaller_point": overlap_point   / covered_ktco2,
        "overlap_share_of_smaller_low":   overlap_low_out / covered_ktco2,
        "overlap_share_of_smaller_high":  overlap_high_out / covered_ktco2,
        "lognorm_sigma_central":  sigma_central,
        "lognorm_sigma_range":    f"{sigma_central - sigma_delta:.1f} – {sigma_central + sigma_delta:.1f}",
        "lognorm_mu_point":       estimates["point"]["mu"],
        "lower_truncation_tco2":  lower_trunc_tco2,
        "mean_facility_size_tco2": mean_size_tco2,
        "notes": (
            f"n={n_facilities}, mean size={mean_size_tco2:,.0f} tCO2/facility. "
            f"Lower truncation={lower_trunc_tco2:,.0f} tCO2/facility "
            f"(1,500kL/3yr * 2.32 tCO2/kL). "
            f"GX-ETS threshold=100,000 tCO2/facility. "
            f"Sigma={sigma_central} central; range {sigma_central-sigma_delta:.1f}-{sigma_central+sigma_delta:.1f}. "
            "High uncertainty: no facility-level data available for GX-ETS."
        ),
    }


def estimate_three_way_overlap(pair3: dict, pair4: dict, pair5: dict,
                                gxets_total_kt: float) -> dict:
    """
    Carbon Tax ∩ GX-ETS ∩ Tokyo CaT ≈ GX-ETS ∩ Tokyo CaT
    Because carbon tax ⊃ combustion CO2 ⊃ sub-national schemes,
    the three-way intersection collapses to GX-ETS × sub-national.
    (The carbon tax does not further restrict the overlap — it is the
    least restrictive of the three instruments on combustion CO2.)
    """
    return {
        "pair":             "Carbon Tax ∩ GX-ETS ∩ Tokyo CaT",
        "instrument_a":     "Japan Carbon Tax",
        "instrument_b":     "GX-ETS + Tokyo CaT",
        "tier":             "Tier 3 (derived)",
        "method":           "Equals GX-ETS × Tokyo CaT (carbon tax is superset of combustion CO2)",
        "overlap_ktco2eq_point": pair4["overlap_ktco2eq_point"],
        "overlap_ktco2eq_low":   pair4["overlap_ktco2eq_low"],
        "overlap_ktco2eq_high":  pair4["overlap_ktco2eq_high"],
        "overlap_mtco2eq_point": pair4["overlap_mtco2eq_point"],
        "overlap_mtco2eq_low":   pair4["overlap_mtco2eq_low"],
        "overlap_mtco2eq_high":  pair4["overlap_mtco2eq_high"],
        "notes": "Three-way overlap ≈ GX-ETS × Tokyo CaT by construction.",
    }


# ---------------------------------------------------------------------------
# Deduplicated total
# ---------------------------------------------------------------------------

def compute_dedup_total(gio_summary: dict,
                         pairs: list[dict]) -> dict:
    """
    Total deduplicated coverage = sum of standalone coverages - sum of pairwise
    overlaps + sum of triple overlaps - ...
    For four instruments A, B, C, D:
      |A∪B∪C∪D| = ΣA - ΣAB + ΣABC - ABCD
    We have:
      A = Carbon Tax   (≈ combustion CO2)
      B = GX-ETS
      C = Tokyo CaT
      D = Saitama ETS
    Since C∩D = 0 and A ⊃ C, A ⊃ D (combustion only):
      |A∪B∪C∪D| = A + B + C + D - AB - AC - AD - BC - BD - (ABC) - (ABD)
                  + higher order terms involving CD = 0
    Simplification: A ⊃ C and A ⊃ D means:
      A∪C = A, A∪D = A  (carbon tax already contains sub-national)
    So: |A∪B∪C∪D| = A + B - A∩B + (C-A∩B∩C) + (D-A∩B∩D)
    Which reduces to:
      = A + (B - A∩B) + (C - B∩C) + (D - B∩D)
      = A + GX-ETS unique + Tokyo unique + Saitama unique
    """
    nat = gio_summary["total_excl_lulucf_mtco2eq"]
    co2_combustion_kt = gio_summary["co2_energy_mtco2"] * 1_000

    # Pair results by label
    pair_dict = {p["pair"]: p for p in pairs if "∩" not in p["pair"]}

    ct_total   = co2_combustion_kt
    gx_total   = nat * 0.60 * 1_000        # kt CO2eq
    tok_total  = 11_320.0
    sai_total  =  6_300.0

    ct_gx_pt   = pair_dict["Carbon Tax x GX-ETS"]["overlap_ktco2eq_point"]
    ct_gx_lo   = pair_dict["Carbon Tax x GX-ETS"]["overlap_ktco2eq_low"]
    ct_gx_hi   = pair_dict["Carbon Tax x GX-ETS"]["overlap_ktco2eq_high"]

    gx_tok_pt  = pair_dict["GX-ETS x Tokyo Cap-and-Trade"]["overlap_ktco2eq_point"]
    gx_tok_lo  = pair_dict["GX-ETS x Tokyo Cap-and-Trade"]["overlap_ktco2eq_low"]
    gx_tok_hi  = pair_dict["GX-ETS x Tokyo Cap-and-Trade"]["overlap_ktco2eq_high"]

    gx_sai_pt  = pair_dict["GX-ETS x Saitama ETS"]["overlap_ktco2eq_point"]
    gx_sai_lo  = pair_dict["GX-ETS x Saitama ETS"]["overlap_ktco2eq_low"]
    gx_sai_hi  = pair_dict["GX-ETS x Saitama ETS"]["overlap_ktco2eq_high"]

    # Deduplicated total (point and range)
    # = Carbon Tax + (GX-ETS - CT∩GX) + (Tokyo - GX∩Tokyo) + (Saitama - GX∩Saitama)
    def dedup(ct_gx, gx_tok, gx_sai):
        return ct_total + (gx_total - ct_gx) + (tok_total - gx_tok) + (sai_total - gx_sai)

    dedup_pt = dedup(ct_gx_pt, gx_tok_pt, gx_sai_pt)
    # Conservative (smallest dedup = most overlap subtracted)
    dedup_lo = dedup(ct_gx_hi, gx_tok_hi, gx_sai_hi)
    # Generous (largest dedup = least overlap subtracted)
    dedup_hi = dedup(ct_gx_lo, gx_tok_lo, gx_sai_lo)

    log.info("=== DEDUPLICATED TOTAL ===")
    log.info(f"  Carbon Tax standalone       : {ct_total/1000:,.1f} Mt CO2")
    log.info(f"  GX-ETS unique (net of CT)   : {(gx_total - ct_gx_pt)/1000:,.1f} Mt CO2eq")
    log.info(f"  Tokyo CaT unique (net of GX): {(tok_total - gx_tok_pt)/1000:,.3f} Mt CO2")
    log.info(f"  Saitama ETS unique (net GX) : {(sai_total - gx_sai_pt)/1000:,.3f} Mt CO2")
    log.info(f"  Deduplicated total (point)  : {dedup_pt/1000:,.1f} Mt CO2eq")
    log.info(f"  Deduplicated total (range)  : [{dedup_lo/1000:,.1f}, {dedup_hi/1000:,.1f}] Mt CO2eq")
    log.info(f"  As % of national GHG (point): {dedup_pt/1000/nat*100:.1f}%")
    log.info(f"  As % of national GHG (range): [{dedup_lo/1000/nat*100:.1f}%, {dedup_hi/1000/nat*100:.1f}%]")

    return {
        "pair":                    "DEDUPLICATED TOTAL (all 4 instruments)",
        "instrument_a":            "All",
        "instrument_b":            "All",
        "tier":                    "Composite",
        "method":                  "Inclusion-exclusion; CT ⊃ sub-national combustion CO2",
        "dedup_ktco2eq_point":     dedup_pt,
        "dedup_ktco2eq_low":       dedup_lo,
        "dedup_ktco2eq_high":      dedup_hi,
        "dedup_mtco2eq_point":     dedup_pt / 1_000,
        "dedup_mtco2eq_low":       dedup_lo / 1_000,
        "dedup_mtco2eq_high":      dedup_hi / 1_000,
        "dedup_share_national_point": dedup_pt / 1_000 / nat,
        "dedup_share_national_low":   dedup_lo / 1_000 / nat,
        "dedup_share_national_high":  dedup_hi / 1_000 / nat,
        "national_ghg_mt":         nat,
        "notes": (
            "Formula: CT + (GX-ETS - CT∩GX) + (Tokyo - GX∩Tokyo) + (Saitama - GX∩Saitama). "
            "Valid because CT ⊃ combustion CO2 ⊃ sub-national ETS; Tokyo ∩ Saitama = 0."
        ),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log.info("=== 02_estimate.py START ===")

    # Load cleaned data
    gio_summary = pd.read_csv(PROC / "gio_summary_2023.csv").iloc[0].to_dict()
    annex_df    = pd.read_csv(PROC / "gio_annex_sectors_2023.csv")
    inst_df     = pd.read_csv(PROC / "instrument_parameters.csv")

    log.info(f"  National GHG (excl.LULUCF): {gio_summary['total_excl_lulucf_mtco2eq']:.1f} Mt")

    pairs = []

    # Pair 1: Carbon Tax × Tokyo CaT
    log.info("Estimating Pair 1: Carbon Tax x Tokyo CaT ...")
    pairs.append(estimate_carbon_tax_x_subnational(
        "Tokyo Cap-and-Trade", 11_320.0,
        gio_summary["total_excl_lulucf_mtco2eq"]))

    # Pair 2: Carbon Tax × Saitama ETS
    log.info("Estimating Pair 2: Carbon Tax x Saitama ETS ...")
    pairs.append(estimate_carbon_tax_x_subnational(
        "Saitama ETS", 6_300.0,
        gio_summary["total_excl_lulucf_mtco2eq"]))

    # Pair 3: Carbon Tax × GX-ETS
    log.info("Estimating Pair 3: Carbon Tax x GX-ETS ...")
    pairs.append(estimate_carbon_tax_x_gxets(gio_summary, annex_df))

    # Pair 4: GX-ETS × Tokyo CaT
    log.info("Estimating Pair 4: GX-ETS x Tokyo CaT ...")
    pairs.append(estimate_gxets_x_subnational(
        "Tokyo Cap-and-Trade",
        covered_ktco2=11_320.0,
        n_facilities=1_200,
        lower_threshold_kl=1_500,
        national_ghg_mt=gio_summary["total_excl_lulucf_mtco2eq"],
        sigma_central=1.2,
        sigma_delta=0.3))

    # Pair 5: GX-ETS × Saitama ETS
    log.info("Estimating Pair 5: GX-ETS x Saitama ETS ...")
    pairs.append(estimate_gxets_x_subnational(
        "Saitama ETS",
        covered_ktco2=6_300.0,
        n_facilities=564,
        lower_threshold_kl=1_500,
        national_ghg_mt=gio_summary["total_excl_lulucf_mtco2eq"],
        sigma_central=1.2,
        sigma_delta=0.3))

    # Three-way: CT ∩ GX ∩ Tokyo
    pair4_ref = next(p for p in pairs if p["pair"] == "GX-ETS x Tokyo Cap-and-Trade")
    pair5_ref = next(p for p in pairs if p["pair"] == "GX-ETS x Saitama ETS")
    pair3_ref = next(p for p in pairs if p["pair"] == "Carbon Tax x GX-ETS")
    pairs.append(estimate_three_way_overlap(pair3_ref, pair4_ref, pair5_ref,
                                             gio_summary["total_excl_lulucf_mtco2eq"] * 0.60 * 1_000))

    # Deduplicated total
    dedup = compute_dedup_total(gio_summary, pairs)

    # Build results dataframe (pairs only — dedup goes to separate row)
    results_df = pd.DataFrame(pairs)
    results_df.to_csv(PROC / "overlap_results.csv", index=False)
    log.info("Wrote overlap_results.csv")

    # Dedup summary
    pd.DataFrame([dedup]).to_csv(PROC / "dedup_total.csv", index=False)
    log.info("Wrote dedup_total.csv")

    log.info("=== 02_estimate.py COMPLETE ===")


if __name__ == "__main__":
    main()
