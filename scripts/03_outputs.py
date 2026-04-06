"""
==============================================================================
Carbon Pricing Coverage Overlap Analysis — Japan Case
Script:  03_outputs.py
Purpose: Read overlap_results.csv and dedup_total.csv; produce final tables
         and publication-quality figures in outputs/tables/ and outputs/figures/.
==============================================================================
Outputs:
  tables/
    japan_instrument_summary.csv     — standalone coverage per instrument
    japan_overlap_matrix.csv         — pairwise overlap (point + range)
    japan_dedup_summary.csv          — deduplicated total

  figures/
    japan_coverage_bars.png          — stacked bar: standalone vs deduplicated
    japan_overlap_matrix_heatmap.png — overlap shares heatmap
    japan_uncertainty_ranges.png     — point + range for each overlap pair
==============================================================================
"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.ticker import FuncFormatter

REPO = Path(__file__).resolve().parents[1]
PROC = REPO / "data" / "processed"
TABS = REPO / "outputs" / "tables"
FIGS = REPO / "outputs" / "figures"
TABS.mkdir(parents=True, exist_ok=True)
FIGS.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger(__name__)

# Colour palette — World Bank style
WB_BLUE      = "#002244"
WB_LIGHTBLUE = "#0071BC"
WB_ORANGE    = "#F4A261"
WB_GREEN     = "#00A651"
WB_GREY      = "#7C8A96"
WB_LIGHTGREY = "#DCDCDC"
COLORS       = [WB_BLUE, WB_LIGHTBLUE, WB_ORANGE, WB_GREEN]


def mt_fmt(x, pos):
    return f"{x:,.0f}"


# ---------------------------------------------------------------------------
# 1. Instrument summary table
# ---------------------------------------------------------------------------
def build_instrument_summary(inst_df: pd.DataFrame,
                              gio_summary: pd.Series) -> pd.DataFrame:
    nat = gio_summary["total_excl_lulucf_mtco2eq"]
    rows = []
    for _, row in inst_df.iterrows():
        rows.append({
            "Instrument":           row["instrument"],
            "Type":                 row["type"],
            "Level":                row["level"],
            "Reference Period":     row["reference_period"],
            "Gas Scope":            row["gas_scope"],
            "Threshold":            row["threshold"],
            "Covered (Mt CO2eq)":   round(row["covered_mtco2eq"], 2),
            "Share of National (%)": round(row["coverage_fraction_national"] * 100, 1),
            "Estimation Tier":      row["estimation_tier"],
            "Source":               row["source"],
            "Notes":                row["notes"],
        })
    df = pd.DataFrame(rows)
    df.to_csv(TABS / "japan_instrument_summary.csv", index=False)
    log.info("Wrote japan_instrument_summary.csv")
    return df


# ---------------------------------------------------------------------------
# 2. Overlap matrix table
# ---------------------------------------------------------------------------
def build_overlap_matrix(results_df: pd.DataFrame) -> pd.DataFrame:
    pair_rows = results_df[~results_df["pair"].str.contains("DEDUP|∩", na=False)].copy()

    instruments = [
        "Japan Carbon Tax",
        "Japan ETS (GX-ETS)",
        "Tokyo Cap-and-Trade",
        "Saitama ETS",
    ]
    n = len(instruments)
    # Build symmetric matrix of point estimates (Mt CO2eq)
    mat_pt = pd.DataFrame(np.nan, index=instruments, columns=instruments)
    mat_lo = pd.DataFrame(np.nan, index=instruments, columns=instruments)
    mat_hi = pd.DataFrame(np.nan, index=instruments, columns=instruments)

    for _, row in pair_rows.iterrows():
        a, b = row["instrument_a"], row["instrument_b"]
        if a in instruments and b in instruments:
            mat_pt.loc[a, b] = row["overlap_mtco2eq_point"]
            mat_pt.loc[b, a] = row["overlap_mtco2eq_point"]
            mat_lo.loc[a, b] = row["overlap_mtco2eq_low"]
            mat_lo.loc[b, a] = row["overlap_mtco2eq_low"]
            mat_hi.loc[a, b] = row["overlap_mtco2eq_high"]
            mat_hi.loc[b, a] = row["overlap_mtco2eq_high"]

    # Tokyo x Saitama = 0 (different prefectures)
    mat_pt.loc["Tokyo Cap-and-Trade", "Saitama ETS"] = 0.0
    mat_pt.loc["Saitama ETS", "Tokyo Cap-and-Trade"] = 0.0
    mat_lo.loc["Tokyo Cap-and-Trade", "Saitama ETS"] = 0.0
    mat_lo.loc["Saitama ETS", "Tokyo Cap-and-Trade"] = 0.0
    mat_hi.loc["Tokyo Cap-and-Trade", "Saitama ETS"] = 0.0
    mat_hi.loc["Saitama ETS", "Tokyo Cap-and-Trade"] = 0.0

    # Flatten to long form for CSV output
    records = []
    for a in instruments:
        for b in instruments:
            if instruments.index(b) <= instruments.index(a):
                continue
            pt = mat_pt.loc[a, b]
            lo = mat_lo.loc[a, b]
            hi = mat_hi.loc[a, b]
            if pd.notna(pt):
                records.append({
                    "Instrument A":           a,
                    "Instrument B":           b,
                    "Overlap (Mt CO2eq) — Point": round(pt, 2),
                    "Overlap (Mt CO2eq) — Low":   round(lo, 2),
                    "Overlap (Mt CO2eq) — High":  round(hi, 2),
                    "Overlap / smaller instrument (point)": round(
                        pair_rows[
                            ((pair_rows["instrument_a"] == a) & (pair_rows["instrument_b"] == b)) |
                            ((pair_rows["instrument_a"] == b) & (pair_rows["instrument_b"] == a))
                        ]["overlap_share_of_smaller_point"].values[0]
                        if len(pair_rows[
                            ((pair_rows["instrument_a"] == a) & (pair_rows["instrument_b"] == b)) |
                            ((pair_rows["instrument_a"] == b) & (pair_rows["instrument_b"] == a))
                        ]) > 0 else np.nan, 3),
                })

    df = pd.DataFrame(records)
    df.to_csv(TABS / "japan_overlap_matrix.csv", index=False)
    log.info("Wrote japan_overlap_matrix.csv")
    return mat_pt, mat_lo, mat_hi, instruments


# ---------------------------------------------------------------------------
# 3. Deduplicated summary table
# ---------------------------------------------------------------------------
def build_dedup_table(dedup_df: pd.DataFrame,
                       inst_df: pd.DataFrame,
                       gio_summary: pd.Series) -> pd.DataFrame:
    nat = gio_summary["total_excl_lulucf_mtco2eq"]

    rows = []
    # Individual coverages first
    for _, row in inst_df.iterrows():
        rows.append({
            "Item":              row["instrument"],
            "Covered (Mt CO2eq) — Point": row["covered_mtco2eq"],
            "Covered (Mt CO2eq) — Low":   row["covered_mtco2eq"],
            "Covered (Mt CO2eq) — High":  row["covered_mtco2eq"],
            "Share of National (%) — Point": row["coverage_fraction_national"] * 100,
            "Type": "Individual instrument",
        })

    # Deduplicated total
    d = dedup_df.iloc[0]
    rows.append({
        "Item":              "Deduplicated total (all 4 instruments)",
        "Covered (Mt CO2eq) — Point": d["dedup_mtco2eq_point"],
        "Covered (Mt CO2eq) — Low":   d["dedup_mtco2eq_low"],
        "Covered (Mt CO2eq) — High":  d["dedup_mtco2eq_high"],
        "Share of National (%) — Point": d["dedup_share_national_point"] * 100,
        "Type": "Deduplicated",
    })

    df = pd.DataFrame(rows)
    for col in ["Covered (Mt CO2eq) — Point", "Covered (Mt CO2eq) — Low",
                "Covered (Mt CO2eq) — High", "Share of National (%) — Point"]:
        df[col] = df[col].round(2)

    df.to_csv(TABS / "japan_dedup_summary.csv", index=False)
    log.info("Wrote japan_dedup_summary.csv")
    return df


# ---------------------------------------------------------------------------
# Figure 1: Coverage bar chart
# ---------------------------------------------------------------------------
def fig_coverage_bars(inst_df: pd.DataFrame,
                       dedup_df: pd.DataFrame,
                       gio_summary: pd.Series) -> None:
    nat = gio_summary["total_excl_lulucf_mtco2eq"]

    items = list(inst_df["instrument"]) + ["Deduplicated total"]
    values_pt = list(inst_df["covered_mtco2eq"]) + [float(dedup_df.iloc[0]["dedup_mtco2eq_point"])]
    values_lo = list(inst_df["covered_mtco2eq"]) + [float(dedup_df.iloc[0]["dedup_mtco2eq_low"])]
    values_hi = list(inst_df["covered_mtco2eq"]) + [float(dedup_df.iloc[0]["dedup_mtco2eq_high"])]

    fig, ax = plt.subplots(figsize=(10, 5.5))

    bar_colors = COLORS + [WB_GREY]
    bars = ax.barh(items, values_pt, color=bar_colors, height=0.55, zorder=3)

    # Error bars for deduplicated total only
    idx_dedup = len(items) - 1
    ax.errorbar(values_pt[idx_dedup], idx_dedup,
                xerr=[[values_pt[idx_dedup] - values_lo[idx_dedup]],
                      [values_hi[idx_dedup] - values_pt[idx_dedup]]],
                fmt="none", color="black", capsize=6, lw=1.8, zorder=5)

    # National total reference line
    ax.axvline(nat, color="black", lw=1.2, ls="--", alpha=0.6, zorder=2)
    ax.text(nat + 5, ax.get_ylim()[1] * 0.02,
            f"National GHG\n{nat:.0f} Mt CO2eq",
            va="bottom", ha="left", fontsize=8, color="black", alpha=0.7)

    # Value labels
    for i, (v, bar) in enumerate(zip(values_pt, bars)):
        pct = v / nat * 100
        ax.text(v + 3, bar.get_y() + bar.get_height() / 2,
                f"{v:,.0f} Mt  ({pct:.1f}%)",
                va="center", ha="left", fontsize=8.5, color="#333333")

    ax.set_xlabel("Covered emissions (MtCO₂e, 2023)", fontsize=10)
    ax.set_xlim(0, nat * 1.15)
    ax.set_title("Japan Carbon Pricing: Instrument Coverage (CY2023)",
                 fontsize=12, fontweight="bold", pad=12)
    ax.set_yticks(range(len(items)))
    ax.set_yticklabels(items, fontsize=9.5)
    ax.xaxis.set_major_formatter(FuncFormatter(mt_fmt))
    ax.grid(axis="x", alpha=0.25, color="#CCCCCC", zorder=1)
    ax.spines[["top", "right"]].set_visible(False)

    fig.text(0.01, -0.02,
             "Sources: METI GX-ETS (2026), GIO UNFCCC submission (2025), Tokyo Metro Gov (2024), "
             "Saitama Prefecture (2023).\n"
             "Note: Deduplicated total error bar reflects estimation uncertainty in log-normal "
             "distribution parameters (sigma ±0.3) and process CO2 attribution (80–100%).",
             fontsize=7.5, color="#555555", wrap=True)
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(FIGS / "japan_coverage_bars.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGS / "japan_coverage_bars.svg", bbox_inches="tight")
    plt.close()
    log.info("Saved japan_coverage_bars.png/.svg")


# ---------------------------------------------------------------------------
# Figure 2: Overlap matrix heatmap
# ---------------------------------------------------------------------------
def fig_overlap_heatmap(mat_pt: pd.DataFrame, instruments: list) -> None:
    # Normalise by the smaller instrument (diagonal = standalone)
    standalones_mt = {
        "Japan Carbon Tax":   921.7,
        "Japan ETS (GX-ETS)": 642.6,
        "Tokyo Cap-and-Trade":  11.32,
        "Saitama ETS":           6.30,
    }

    n = len(instruments)
    share_mat = np.full((n, n), np.nan)
    annot_mat = [["" for _ in range(n)] for _ in range(n)]

    for i, a in enumerate(instruments):
        for j, b in enumerate(instruments):
            if i == j:
                share_mat[i, j] = 1.0
                annot_mat[i][j] = "—"
                continue
            val = mat_pt.loc[a, b]
            if pd.notna(val):
                smaller = min(standalones_mt[a], standalones_mt[b])
                share = val / smaller if smaller > 0 else 0
                share_mat[i, j] = share
                annot_mat[i][j] = f"{val:.1f} Mt\n({share*100:.0f}%)"

    fig, ax = plt.subplots(figsize=(7.5, 6))
    im = ax.imshow(share_mat, cmap="YlOrRd", vmin=0, vmax=1, aspect="auto")

    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    short_labels = ["Carbon Tax", "GX-ETS", "Tokyo CaT", "Saitama ETS"]
    ax.set_xticklabels(short_labels, rotation=30, ha="right", fontsize=9.5)
    ax.set_yticklabels(short_labels, fontsize=9.5)

    for i in range(n):
        for j in range(n):
            txt = annot_mat[i][j]
            if txt:
                color = "white" if share_mat[i, j] > 0.55 else "#333333"
                ax.text(j, i, txt, ha="center", va="center",
                        fontsize=8.5, color=color, fontweight="bold" if i == j else "normal")

    cbar = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
    cbar.set_label("Overlap / smaller instrument", fontsize=9)
    cbar.ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x*100:.0f}%"))

    ax.set_title("Japan: Pairwise Coverage Overlap (CY2023)\n"
                 "Cell values: overlap (Mt CO2eq) and share of smaller instrument",
                 fontsize=11, fontweight="bold", pad=10)
    fig.tight_layout()
    fig.savefig(FIGS / "japan_overlap_matrix_heatmap.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGS / "japan_overlap_matrix_heatmap.svg", bbox_inches="tight")
    plt.close()
    log.info("Saved japan_overlap_matrix_heatmap.png/.svg")


# ---------------------------------------------------------------------------
# Figure 3: Uncertainty ranges per pair
# ---------------------------------------------------------------------------
def fig_uncertainty_ranges(results_df: pd.DataFrame,
                             gio_summary: pd.Series) -> None:
    pair_rows = results_df[
        ~results_df["pair"].str.contains("DEDUP|DEDUP|∩", na=False)
    ].copy()

    labels = {
        "Carbon Tax x Tokyo Cap-and-Trade": "CT × Tokyo CaT",
        "Carbon Tax x Saitama ETS":         "CT × Saitama ETS",
        "Carbon Tax x GX-ETS":              "CT × GX-ETS",
        "GX-ETS x Tokyo Cap-and-Trade":     "GX-ETS × Tokyo CaT",
        "GX-ETS x Saitama ETS":             "GX-ETS × Saitama ETS",
    }
    tier_colors = {"Tier 2": WB_GREEN, "Tier 2/3": WB_LIGHTBLUE, "Tier 3": WB_ORANGE}

    fig, ax = plt.subplots(figsize=(9, 5))

    y_pos = list(range(len(pair_rows)))[::-1]  # reverse so CT pairs are at top
    handles_added = set()

    for idx, (_, row) in enumerate(pair_rows.iterrows()):
        y    = y_pos[idx]
        pt   = row["overlap_mtco2eq_point"]
        lo   = row["overlap_mtco2eq_low"]
        hi   = row["overlap_mtco2eq_high"]
        tier = row["tier"]
        color = tier_colors.get(tier, WB_GREY)

        # Range bar
        ax.barh(y, hi - lo, left=lo, height=0.4,
                color=color, alpha=0.35, zorder=2)
        # Point estimate
        ax.plot(pt, y, "D", color=color, ms=8, zorder=4,
                label=tier if tier not in handles_added else "")
        handles_added.add(tier)
        # Range caps
        ax.plot([lo, hi], [y, y], "-", color=color, lw=2.5, zorder=3)

        label = labels.get(row["pair"], row["pair"])
        ax.text(-2, y, label, ha="right", va="center", fontsize=9, color="#222222")
        ax.text(hi + 1, y,
                f"  {pt:.1f} [{lo:.1f}–{hi:.1f}] Mt",
                ha="left", va="center", fontsize=8.5, color="#444444")

    ax.set_xlabel("Overlap (MtCO₂e, 2023)", fontsize=10)
    ax.set_yticks([])
    ax.set_xlim(-30, 720)
    ax.set_title("Japan Carbon Pricing: Pairwise Overlap Estimates with Uncertainty Ranges",
                 fontsize=11, fontweight="bold", pad=10)
    ax.grid(axis="x", alpha=0.25, color="#CCCCCC", zorder=1)
    ax.spines[["top", "right", "left"]].set_visible(False)

    legend_patches = [
        mpatches.Patch(color=tier_colors["Tier 2"],   label="Tier 2 — Definitional"),
        mpatches.Patch(color=tier_colors["Tier 2/3"], label="Tier 2/3 — Registry + sectoral"),
        mpatches.Patch(color=tier_colors["Tier 3"],   label="Tier 3 — Log-normal distribution"),
    ]
    ax.legend(handles=legend_patches, loc="lower right", fontsize=8.5, framealpha=0.8)

    fig.text(0.01, -0.03,
             "Diamond = point estimate. Shaded bar = low–high range. "
             "Tier 3 ranges reflect sigma ±0.3 in log-normal fit. "
             "Tier 2/3 range reflects 80–100% process CO2 attribution to GX-ETS.",
             fontsize=7.5, color="#555555")
    fig.tight_layout(rect=[0, 0.05, 1, 1])
    fig.savefig(FIGS / "japan_uncertainty_ranges.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGS / "japan_uncertainty_ranges.svg", bbox_inches="tight")
    plt.close()
    log.info("Saved japan_uncertainty_ranges.png/.svg")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log.info("=== 03_outputs.py START ===")

    gio_summary = pd.read_csv(PROC / "gio_summary_2023.csv").iloc[0]
    inst_df     = pd.read_csv(PROC / "instrument_parameters.csv")
    results_df  = pd.read_csv(PROC / "overlap_results.csv")
    dedup_df    = pd.read_csv(PROC / "dedup_total.csv")

    # Tables
    build_instrument_summary(inst_df, gio_summary)
    mat_pt, mat_lo, mat_hi, instruments = build_overlap_matrix(results_df)
    build_dedup_table(dedup_df, inst_df, gio_summary)

    # Figures
    fig_coverage_bars(inst_df, dedup_df, gio_summary)
    fig_overlap_heatmap(mat_pt, instruments)
    fig_uncertainty_ranges(results_df, gio_summary)

    log.info("=== 03_outputs.py COMPLETE ===")


if __name__ == "__main__":
    main()
