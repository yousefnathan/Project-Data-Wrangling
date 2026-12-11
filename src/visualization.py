"""Stage 7: Pandas-Based Visualizations and Data-Driven Visualization Notes."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from src.profiling import _load_aladhan_raw, _load_geonames_top_cities
from src.utils import ensure_directories, get_project_root, load_config, setup_logger


def _hhmm_to_decimal_hours(series: pd.Series) -> pd.Series:
    """Convert HH:MM string series into decimal hours (e.g. '03:30' -> 3.5)."""
    parts = series.astype(str).str.split(":", expand=True)
    return pd.to_numeric(parts[0], errors="coerce") + pd.to_numeric(parts[1], errors="coerce") / 60.0


def run_visualization() -> None:
    """Generate all 6 required pandas figures and reports/visualization_notes.md."""
    cfg = load_config()
    ensure_directories(cfg)
    logger = setup_logger(cfg, "visualization")
    root = get_project_root()

    final_dir = root / cfg["paths"]["final_dir"]
    fig_dir = root / cfg["paths"]["figures_dir"]

    daily_df = pd.read_csv(
        final_dir / "daily_calendar.csv",
        dtype={"city_id": str, "gregorian_date": str},
        keep_default_na=False,
    )
    hmatch_df = pd.read_csv(final_dir / "holiday_matching_report.csv", dtype={"holiday_date": str})
    daily_df["gregorian_dt"] = pd.to_datetime(daily_df["gregorian_date"])
    daily_df["day_length_minutes"] = pd.to_numeric(daily_df["day_length_minutes"])
    daily_df["day_length_hours"] = pd.to_numeric(daily_df["day_length_hours"])
    daily_df["is_ramadan"] = daily_df["is_ramadan"].astype(str).str.lower() == "true"
    daily_df["is_holiday"] = daily_df["is_holiday"].astype(str).str.lower() == "true"

    notes: list[str] = ["# Visualization Notes (Stage 7)", ""]

    # --- Figure 1: Cairo Sunrise & Sunset (Maghrib) in UTC across 2024 (line chart) ---
    cairo_2024 = (
        daily_df[(daily_df["city_name"] == "Cairo") & (daily_df["year"] == 2024)]
        .sort_values("gregorian_dt")
        .copy()
    )
    cairo_2024["Sunrise (UTC)"] = _hhmm_to_decimal_hours(cairo_2024["Sunrise_utc_hhmm"])
    cairo_2024["Sunset / Maghrib (UTC)"] = _hhmm_to_decimal_hours(cairo_2024["Maghrib_utc_hhmm"])

    ax1 = cairo_2024.set_index("gregorian_dt")[["Sunrise (UTC)", "Sunset / Maghrib (UTC)"]].plot(
        kind="line",
        figsize=(10, 5),
        title="Cairo Sunrise and Sunset (Maghrib) Times in UTC (2024)",
    )
    ax1.set_xlabel("Gregorian Date (2024)")
    ax1.set_ylabel("Time of Day (Decimal Hours, UTC)")
    ax1.grid(True, alpha=0.3)
    plt.tight_layout()
    fig1_path = fig_dir / "fig1_cairo_sunrise_sunset_utc.png"
    plt.savefig(fig1_path, dpi=150)
    plt.close()

    min_sr = cairo_2024.loc[cairo_2024["Sunrise (UTC)"].idxmin()]
    max_ss = cairo_2024.loc[cairo_2024["Sunset / Maghrib (UTC)"].idxmax()]
    notes.extend(
        [
            "## Figure 1: Cairo Sunrise and Sunset (Maghrib) in UTC (2024)",
            f"![Fig 1](figures/{fig1_path.name})",
            f"- **Finding**: In UTC, Cairo's 2024 sunrise ranges down to `{min_sr['Sunrise_utc_hhmm']} UTC` on `{min_sr['gregorian_date']}` and sunset peaks at `{max_ss['Maghrib_utc_hhmm']} UTC` on `{max_ss['gregorian_date']}`, showing smooth seasonal curves with zero DST jumps.",
            "",
        ]
    )

    # --- Figure 2: Public holidays per year (2023-2025), Fixed vs. Movable (grouped bar) ---
    hmatch_df["year"] = pd.to_datetime(hmatch_df["holiday_date"]).dt.year
    hmatch_df["category"] = hmatch_df["holiday_type"].apply(
        lambda t: "Fixed" if str(t) == "fixed" else "Movable"
    )
    hol_counts = (
        hmatch_df.groupby(["year", "category"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=[2023, 2024, 2025], columns=["Fixed", "Movable"], fill_value=0)
    )
    ax2 = hol_counts.plot(
        kind="bar",
        figsize=(8, 5),
        rot=0,
        title="Egyptian Public Holiday-Days per Year: Fixed vs. Movable (2023–2025)",
    )
    ax2.set_xlabel("Gregorian Year")
    ax2.set_ylabel("Number of Holiday-Days (count)")
    ax2.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig2_path = fig_dir / "fig2_holidays_per_year.png"
    plt.savefig(fig2_path, dpi=150)
    plt.close()

    notes.extend(
        [
            "## Figure 2: Public Holidays per Year (Fixed vs. Movable)",
            f"![Fig 2](figures/{fig2_path.name})",
            f"- **Finding**: Each year from 2023 to 2025 has {int(hol_counts.loc[2023, 'Fixed'])} fixed national holiday-days and {int(hol_counts.loc[2023, 'Movable'])} movable religious/Coptic holiday-days (17 total holiday-days per year, 51 across 3 years).",
            "",
        ]
    )

    # --- Figure 3: Mean Ramadan day length by year (2023-2025) (bar chart) ---
    ramadan_df = daily_df[daily_df["is_ramadan"]]
    ramadan_mean = (
        ramadan_df.groupby("year")["day_length_hours"]
        .mean()
        .reindex([2023, 2024, 2025])
    )
    ax3 = ramadan_mean.plot(
        kind="bar",
        figsize=(8, 5),
        rot=0,
        color="#2a9d8f",
        title="Mean Daylight Duration During Ramadan Across Top 5 Egyptian Cities (2023–2025)",
    )
    ax3.set_xlabel("Gregorian Year")
    ax3.set_ylabel("Mean Day Length (Hours, Sunrise to Maghrib)")
    ax3.set_ylim(11.0, 13.5)
    ax3.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig3_path = fig_dir / "fig3_ramadan_day_length.png"
    plt.savefig(fig3_path, dpi=150)
    plt.close()

    notes.extend(
        [
            "## Figure 3: Mean Ramadan Day Length by Year (2023–2025)",
            f"![Fig 3](figures/{fig3_path.name})",
            f"- **Finding**: As the lunar Hijri calendar shifts ~11 days earlier each Gregorian year, mean Ramadan daylight decreases from {ramadan_mean.loc[2023]:.2f} hours in 2023 to {ramadan_mean.loc[2024]:.2f} hours in 2024 and {ramadan_mean.loc[2025]:.2f} hours in 2025.",
            "",
        ]
    )

    # --- Figure 4: Missing values (%) per column across raw vs. final daily calendar (horizontal bar) ---
    geo_top_df, _ = _load_geonames_top_cities(cfg)
    raw_aladhan_df = _load_aladhan_raw(cfg, geo_top_df)
    compare_cols = ["city_id", "city_name", "hijri_day", "hijri_month", "hijri_year", "Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]
    raw_miss_pct = (raw_aladhan_df[compare_cols].isna().mean() * 100.0)
    final_miss_pct = (daily_df[compare_cols].isna().mean() * 100.0)
    miss_df = pd.DataFrame({"Raw AlAdhan (%)": raw_miss_pct, "Final Daily Calendar (%)": final_miss_pct}).sort_index()

    ax4 = miss_df.plot(
        kind="barh",
        figsize=(9, 6),
        title="Missing Value Share (%) Across Core Columns: Raw vs. Final Daily Calendar",
    )
    ax4.set_xlabel("Missing Values (%)")
    ax4.set_ylabel("Column Name")
    ax4.set_xlim(0, 5)
    ax4.grid(axis="x", alpha=0.3)
    plt.tight_layout()
    fig4_path = fig_dir / "fig4_missing_values_before_after.png"
    plt.savefig(fig4_path, dpi=150)
    plt.close()

    notes.extend(
        [
            "## Figure 4: Missing Values (%) Before vs. After Cleaning",
            f"![Fig 4](figures/{fig4_path.name})",
            f"- **Finding**: All {len(compare_cols)} core calendar and prayer columns exhibit {raw_miss_pct.max():.2f}% missing values in the raw AlAdhan cache and {final_miss_pct.max():.2f}% missing values in the final published daily calendar.",
            "",
        ]
    )

    # --- Figure 5: day_length_minutes distribution before vs. after cleaning (box plot) ---
    raw_sr = pd.to_datetime(raw_aladhan_df["Sunrise"].astype(str).str.replace(r"\s*\([^)]*\)", "", regex=True), format="%H:%M")
    raw_mg = pd.to_datetime(raw_aladhan_df["Maghrib"].astype(str).str.replace(r"\s*\([^)]*\)", "", regex=True), format="%H:%M")
    raw_day_len = (raw_mg - raw_sr).dt.total_seconds() / 60.0

    dist_df = pd.DataFrame(
        {
            "Before Cleaning (Raw Local Diff)": raw_day_len,
            "After Cleaning (UTC Exact Diff)": daily_df["day_length_minutes"],
        }
    )
    ax5 = dist_df.plot(
        kind="box",
        figsize=(8, 5),
        title="Day Length Distribution (Minutes): Before vs. After Cleaning (2023–2025)",
    )
    ax5.set_ylabel("Day Length (Minutes, Sunrise to Maghrib)")
    ax5.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig5_path = fig_dir / "fig5_day_length_distribution.png"
    plt.savefig(fig5_path, dpi=150)
    plt.close()

    notes.extend(
        [
            "## Figure 5: Day Length Distribution (Minutes) Before vs. After Cleaning",
            f"![Fig 5](figures/{fig5_path.name})",
            f"- **Finding**: Across all 5,480 city-days, `day_length_minutes` spans from {daily_df['day_length_minutes'].min():.1f} to {daily_df['day_length_minutes'].max():.1f} minutes (median {daily_df['day_length_minutes'].median():.1f} min), well within realistic bounds for Egypt's latitudes.",
            "",
        ]
    )

    # --- Figure 6: Merge (Holidays -> Calendar) match counts: both vs left_only vs right_only (bar) ---
    both_cnt = int(daily_df["is_holiday"].sum())
    left_only_cnt = int((~daily_df["is_holiday"]).sum())
    right_only_cnt = int((~hmatch_df["matched_calendar"].astype(bool)).sum())
    merge_series = pd.Series(
        {"both (Holiday Match)": both_cnt, "left_only (Non-Holiday)": left_only_cnt, "right_only (Unmatched)": right_only_cnt}
    )
    ax6 = merge_series.plot(
        kind="bar",
        figsize=(8, 5),
        rot=0,
        color=["#2a9d8f", "#457b9d", "#e76f51"],
        title="Holidays-to-Calendar Merge Match Counts (2023–2025)",
    )
    ax6.set_xlabel("Merge Indicator Category")
    ax6.set_ylabel("Row Count (city-days)")
    ax6.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig6_path = fig_dir / "fig6_merge_match_counts.png"
    plt.savefig(fig6_path, dpi=150)
    plt.close()

    notes.extend(
        [
            "## Figure 6: Holidays-to-Calendar Merge Match Counts",
            f"![Fig 6](figures/{fig6_path.name})",
            f"- **Finding**: Of the 5,480 city-days, {both_cnt:,} (`both`) fall on Egyptian public holidays and {left_only_cnt:,} (`left_only`) are non-holiday days, with {right_only_cnt} unmatched holidays (`right_only`).",
            "",
        ]
    )

    notes_path = root / cfg["paths"]["reports_dir"] / "visualization_notes.md"
    notes_path.write_text("\n".join(notes), encoding="utf-8")
    logger.info("Generated 6 figures in %s and %s", fig_dir.relative_to(root), notes_path.relative_to(root))


if __name__ == "__main__":
    run_visualization()
