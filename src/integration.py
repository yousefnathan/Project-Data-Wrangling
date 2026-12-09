"""Stage 5: Multi-Source Integration, Cardinality Validation, and Integration Report."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.utils import ensure_directories, get_project_root, load_config, setup_logger


def _merge_counts(merge_series: pd.Series) -> dict[str, int]:
    """Return exact counts for both, left_only, and right_only from a _merge column."""
    vc = merge_series.value_counts().to_dict()
    return {
        "both": int(vc.get("both", 0)),
        "left_only": int(vc.get("left_only", 0)),
        "right_only": int(vc.get("right_only", 0)),
    }


def run_integration() -> None:
    """Execute Stage 5 merges, cardinality checks, and generate integration_report.md."""
    cfg = load_config()
    ensure_directories(cfg)
    logger = setup_logger(cfg, "integration")
    root = get_project_root()

    interim_dir = root / cfg["paths"]["interim_dir"]
    cal_df = pd.read_csv(interim_dir / "calendar_transformed.csv", dtype={"city_id": str, "gregorian_date": str})
    cities_df = pd.read_csv(interim_dir / "cities_clean.csv", dtype={"city_id": str})
    holidays_df = pd.read_csv(interim_dir / "holidays_clean.csv", dtype={"holiday_date": str})
    long_df = pd.read_csv(interim_dir / "prayer_times_long.csv", dtype={"city_id": str, "gregorian_date": str})

    cal_rows_initial = len(cal_df)
    long_rows_initial = len(long_df)
    logger.info(
        "Loaded Stage 4/3 inputs: calendar=%d, cities=%d, holidays=%d, long=%d",
        cal_rows_initial,
        len(cities_df),
        len(holidays_df),
        long_rows_initial,
    )

    # --- Merge 1: Cities -> Calendar (many_to_one on city_id) ---
    cities_for_merge = cities_df[["city_id", "arabic_name", "latitude", "longitude", "population", "timezone"]]
    m1_df = cal_df.merge(
        cities_for_merge,
        on="city_id",
        how="left",
        validate="many_to_one",
        indicator=True,
    )
    m1_counts = _merge_counts(m1_df["_merge"])
    m1_df = m1_df.drop(columns=["_merge"])
    cal_rows_after_m1 = len(m1_df)

    logger.info(
        "Merge 1 (Cities -> Calendar on city_id, m:1): before=%d, after=%d, both=%d, left_only=%d, right_only=%d",
        cal_rows_initial,
        cal_rows_after_m1,
        m1_counts["both"],
        m1_counts["left_only"],
        m1_counts["right_only"],
    )

    # --- Merge 2: Aggregated Holidays -> Calendar (many_to_one on gregorian_date == holiday_date) ---
    holidays_agg = (
        holidays_df.groupby("holiday_date", as_index=False)
        .agg(
            holiday_name=("holiday_name", lambda s: "; ".join(dict.fromkeys(s.astype(str)))),
            holiday_type=("holiday_type", lambda s: "; ".join(dict.fromkeys(s.astype(str)))),
        )
    )

    m2_outer = m1_df.merge(
        holidays_agg,
        left_on="gregorian_date",
        right_on="holiday_date",
        how="outer",
        validate="many_to_one",
        indicator=True,
    )
    m2_counts = _merge_counts(m2_outer["_merge"])

    unmatched_holidays_df = m2_outer[m2_outer["_merge"] == "right_only"][["holiday_date", "holiday_name", "holiday_type"]]

    # Keep the 5,480 calendar rows
    integrated_df = m2_outer[m2_outer["_merge"] != "right_only"].copy()
    integrated_df["is_holiday"] = integrated_df["_merge"] == "both"
    integrated_df["holiday_name"] = integrated_df["holiday_name"].fillna("")
    integrated_df["holiday_type"] = integrated_df["holiday_type"].fillna("")
    integrated_df = integrated_df.drop(columns=["_merge", "holiday_date"]).reset_index(drop=True)
    cal_rows_after_m2 = len(integrated_df)

    logger.info(
        "Merge 2 (Holidays -> Calendar on gregorian_date, m:1): before=%d, after=%d, both=%d, left_only=%d, right_only=%d",
        cal_rows_after_m1,
        cal_rows_after_m2,
        m2_counts["both"],
        m2_counts["left_only"],
        m2_counts["right_only"],
    )

    # Attach is_holiday and holiday_name to prayer_times_long
    long_integrated = long_df.merge(
        holidays_agg[["holiday_date", "holiday_name"]],
        left_on="gregorian_date",
        right_on="holiday_date",
        how="left",
        validate="many_to_one",
    )
    long_integrated["is_holiday"] = long_integrated["holiday_name"].notna()
    long_integrated["holiday_name"] = long_integrated["holiday_name"].fillna("")
    long_integrated = long_integrated.drop(columns=["holiday_date"]).reset_index(drop=True)
    long_rows_after = len(long_integrated)

    # Holiday matching report (one row per holiday in holidays_clean.csv)
    cal_date_counts = integrated_df["gregorian_date"].value_counts().to_dict()
    holiday_match_report = holidays_df[["holiday_date", "holiday_name", "arabic_name", "holiday_type", "hijri_rule"]].copy()
    holiday_match_report["matched_city_days"] = holiday_match_report["holiday_date"].map(cal_date_counts).fillna(0).astype(int)
    holiday_match_report["matched_calendar"] = holiday_match_report["matched_city_days"] > 0

    # Save integrated outputs
    daily_out = interim_dir / "daily_calendar_integrated.csv"
    long_out = interim_dir / "prayer_times_long_integrated.csv"
    hmatch_out = interim_dir / "holiday_matching_report.csv"

    integrated_df.to_csv(daily_out, index=False, encoding="utf-8")
    long_integrated.to_csv(long_out, index=False, encoding="utf-8")
    holiday_match_report.to_csv(hmatch_out, index=False, encoding="utf-8")

    # Write reports/integration_report.md
    unmatched_md = (
        "None — all resolved 2023–2025 holiday dates matched the calendar."
        if unmatched_holidays_df.empty
        else unmatched_holidays_df.to_markdown(index=False)
    )
    overlapping_dates = holidays_df[holidays_df.duplicated(subset=["holiday_date"], keep=False)]["holiday_date"].unique().tolist()
    overlap_note = ", ".join(overlapping_dates) if overlapping_dates else "None"

    report_path = root / cfg["paths"]["reports_dir"] / "integration_report.md"
    report_content = f"""# Integration & Cardinality Report (Stage 5)

## 1. Merge Summary & Cardinality Validation

| Merge Step | Left Table | Right Table | Join Key | Cardinality | Rows Before | Rows After | `both` | `left_only` | `right_only` |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| **Merge 1** | `calendar_transformed` | `cities_clean` | `city_id` | `many_to_one` (`m:1`) | {cal_rows_initial:,} | {cal_rows_after_m1:,} | {m1_counts['both']:,} | {m1_counts['left_only']:,} | {m1_counts['right_only']:,} |
| **Merge 2 (Outer Check)** | `calendar + cities` | `holidays_agg` | `gregorian_date == holiday_date` | `many_to_one` (`m:1`) | {cal_rows_after_m1:,} | {cal_rows_after_m2:,} | {m2_counts['both']:,} | {m2_counts['left_only']:,} | {m2_counts['right_only']:,} |
| **Long Table Enrichment** | `prayer_times_long` | `holidays_agg` | `gregorian_date == holiday_date` | `many_to_one` (`m:1`) | {long_rows_initial:,} | {long_rows_after:,} | {int(long_integrated['is_holiday'].sum()):,} | {int((~long_integrated['is_holiday']).sum()):,} | 0 |

---

## 2. Holiday Aggregation & Overlap Handling

- **Raw Cleaned Holiday Rows**: {len(holidays_df)} rows across 2023–2025
- **Unique Holiday Dates (after aggregation)**: {len(holidays_agg)} unique dates
- **Overlapping Holiday Dates Joined with `"; "`**: `{overlap_note}` (prevents row duplication in the 5,480-row daily calendar)
- **Matched Calendar City-Days (`is_holiday == True`)**: {int(integrated_df['is_holiday'].sum()):,} rows ({len(holidays_agg)} unique dates × 5 cities)
- **Non-Holiday Calendar City-Days (`is_holiday == False`)**: {int((~integrated_df['is_holiday']).sum()):,} rows

### Unmatched Holidays (`right_only`)
{unmatched_md}

---

## 3. Output Artifacts

- `data/interim/daily_calendar_integrated.csv`: {cal_rows_after_m2:,} rows × {len(integrated_df.columns)} columns
- `data/interim/prayer_times_long_integrated.csv`: {long_rows_after:,} rows × {len(long_integrated.columns)} columns
- `data/interim/holiday_matching_report.csv`: {len(holiday_match_report)} rows × {len(holiday_match_report.columns)} columns
"""
    report_path.write_text(report_content, encoding="utf-8")
    logger.info("Generated %s", report_path.relative_to(root))


if __name__ == "__main__":
    run_integration()
