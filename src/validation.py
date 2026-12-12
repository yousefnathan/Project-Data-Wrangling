"""Stage 6: Automated Validation Gates, Validation Report, and Final Publishing."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from src.utils import ensure_directories, get_project_root, load_config, setup_logger

PRAYER_COLS = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]
HHMM_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")

COLUMN_DESCRIPTIONS: dict[str, str] = {
    "city_id": "GeoNames unique integer identifier for the city",
    "city_name": "ASCII city name from GeoNames",
    "arabic_name": "Arabic city or holiday name",
    "gregorian_date": "Gregorian calendar date (ISO YYYY-MM-DD)",
    "hijri_date": "Hijri calendar date from AlAdhan HJCoSA (YYYY-MM-DD)",
    "hijri_day": "Hijri day of month (1-30)",
    "hijri_month": "Hijri month number (1-12)",
    "hijri_month_name": "Hijri month English name",
    "hijri_year": "Hijri year (AH)",
    "raw_tz_label": "Raw timezone label extracted from AlAdhan (EET or EEST)",
    "Fajr": "Local Fajr prayer time in Africa/Cairo (HH:MM)",
    "Sunrise": "Local Sunrise time in Africa/Cairo (HH:MM)",
    "Dhuhr": "Local Dhuhr prayer time in Africa/Cairo (HH:MM)",
    "Asr": "Local Asr prayer time in Africa/Cairo (HH:MM)",
    "Maghrib": "Local Maghrib prayer time in Africa/Cairo (HH:MM)",
    "Isha": "Local Isha prayer time in Africa/Cairo (HH:MM)",
    "Fajr_utc": "Fajr timestamp in UTC (ISO-8601)",
    "Sunrise_utc": "Sunrise timestamp in UTC (ISO-8601)",
    "Dhuhr_utc": "Dhuhr timestamp in UTC (ISO-8601)",
    "Asr_utc": "Asr timestamp in UTC (ISO-8601)",
    "Maghrib_utc": "Maghrib timestamp in UTC (ISO-8601)",
    "Isha_utc": "Isha timestamp in UTC (ISO-8601)",
    "Fajr_utc_hhmm": "Fajr time in UTC (HH:MM)",
    "Sunrise_utc_hhmm": "Sunrise time in UTC (HH:MM)",
    "Dhuhr_utc_hhmm": "Dhuhr time in UTC (HH:MM)",
    "Asr_utc_hhmm": "Asr time in UTC (HH:MM)",
    "Maghrib_utc_hhmm": "Maghrib time in UTC (HH:MM)",
    "Isha_utc_hhmm": "Isha time in UTC (HH:MM)",
    "weekday": "Gregorian day of week name",
    "year": "Gregorian calendar year",
    "month": "Gregorian calendar month (1-12)",
    "day": "Gregorian day of month (1-31)",
    "is_ramadan": "Boolean flag indicating Hijri month 9 (Ramadan)",
    "day_length_minutes": "Daylight duration from Sunrise to Maghrib in minutes",
    "day_length_hours": "Daylight duration from Sunrise to Maghrib in hours",
    "latitude": "City latitude in decimal degrees",
    "longitude": "City longitude in decimal degrees",
    "population": "City population from GeoNames",
    "timezone": "IANA timezone identifier (Africa/Cairo)",
    "is_holiday": "Boolean flag indicating Egyptian public holiday",
    "holiday_name": "Public holiday name(s) joined by '; ' if overlapping",
    "holiday_type": "Holiday type (fixed, movable_hijri, movable_coptic)",
    "prayer_name": "Prayer event name (Fajr, Sunrise, Dhuhr, Asr, Maghrib, Isha)",
    "prayer_order": "Chronological prayer order within the day (1-6)",
    "local_time": "Local prayer time in Africa/Cairo (HH:MM)",
    "utc_datetime": "Prayer timestamp in UTC (ISO-8601)",
    "utc_time": "Prayer time in UTC (HH:MM)",
    "holiday_date": "Resolved Gregorian date of the holiday (YYYY-MM-DD)",
    "hijri_rule": "Hijri or Coptic calendar rule used to resolve movable holidays",
    "matched_city_days": "Number of city-days matched in the daily calendar",
    "matched_calendar": "Boolean flag indicating whether holiday date matched the calendar",
}


def check_geonames_reconciliation(
    raw_rows: int,
    selected_rows: int,
    scope_excluded_rows: int,
    rejected_rows: int,
) -> dict[str, Any]:
    """Validate GeoNames source-level reconciliation: raw == selected + scope_excluded + rejected."""
    accounted = selected_rows + scope_excluded_rows + rejected_rows
    reconciled = raw_rows == accounted
    diff = abs(raw_rows - accounted)
    return {
        "check_name": "geonames_source_reconciliation",
        "passed": reconciled,
        "failing_rows": diff,
        "details": (
            f"Raw GeoNames ({raw_rows:,}) == selected ({selected_rows:,}) "
            f"+ scope_excluded ({scope_excluded_rows:,}) + rejected ({rejected_rows:,})."
        ),
    }


def _run_checks(
    cfg: dict[str, Any],
    daily_df: pd.DataFrame,
    long_df: pd.DataFrame,
    raw_aladhan_rows: int,
    rejected_aladhan_rows: int,
    raw_geonames_rows: int = 0,
    selected_geonames_rows: int = 0,
    scope_excluded_geonames_rows: int = 0,
    rejected_geonames_rows: int = 0,
) -> list[dict[str, Any]]:
    """Execute the 11 mandatory validation checks and return structured results."""
    results: list[dict[str, Any]] = []
    expected_n_cities = int(cfg["scope"].get("top_n_cities", 5))
    years = [int(y) for y in cfg["scope"]["years"]]
    expected_dates = set(
        pd.date_range(f"{min(years)}-01-01", f"{max(years)}-12-31", freq="D").strftime("%Y-%m-%d")
    )

    # 1. five_cities_present
    n_cities = int(daily_df["city_id"].nunique())
    results.append(
        {
            "check_name": "five_cities_present",
            "passed": n_cities == expected_n_cities,
            "failing_rows": abs(n_cities - expected_n_cities),
            "details": f"Found {n_cities} unique city_ids (expected {expected_n_cities}).",
        }
    )

    # 2. complete_daily_coverage
    missing_total = 0
    for _, grp in daily_df.groupby("city_id"):
        missing_total += len(expected_dates - set(grp["gregorian_date"]))
    results.append(
        {
            "check_name": "complete_daily_coverage",
            "passed": missing_total == 0,
            "failing_rows": missing_total,
            "details": f"Missing city-days across {min(years)}-{max(years)}: {missing_total} (expected {len(expected_dates)} days/city).",
        }
    )

    # 3. no_duplicate_city_days
    dup_rows = int(daily_df.duplicated(subset=["city_id", "gregorian_date"]).sum())
    results.append(
        {
            "check_name": "no_duplicate_city_days",
            "passed": dup_rows == 0,
            "failing_rows": dup_rows,
            "details": f"Duplicate (city_id, gregorian_date) rows: {dup_rows}.",
        }
    )

    # 4. prayer_chronological_order
    utc_cols = [pd.to_datetime(daily_df[f"{c}_utc"], utc=True, errors="coerce") for c in PRAYER_COLS]
    order_ok = pd.Series(True, index=daily_df.index)
    for i in range(len(utc_cols) - 1):
        order_ok &= utc_cols[i] < utc_cols[i + 1]
    order_fail = int((~order_ok).sum())
    results.append(
        {
            "check_name": "prayer_chronological_order",
            "passed": order_fail == 0,
            "failing_rows": order_fail,
            "details": f"Rows violating Fajr < Sunrise < Dhuhr < Asr < Maghrib < Isha (UTC): {order_fail}.",
        }
    )

    # 5. valid_time_bounds
    time_cols = PRAYER_COLS + [f"{c}_utc_hhmm" for c in PRAYER_COLS]
    time_fail = 0
    for col in time_cols:
        time_fail += int((~daily_df[col].astype(str).str.match(HHMM_RE)).sum())
    results.append(
        {
            "check_name": "valid_time_bounds",
            "passed": time_fail == 0,
            "failing_rows": time_fail,
            "details": f"Out-of-bounds HH:MM values across {len(time_cols)} local/UTC columns: {time_fail}.",
        }
    )

    # 6. no_null_primary_keys
    wide_nulls = int(daily_df[["city_id", "gregorian_date"]].isna().sum().sum())
    long_nulls = int(long_df[["city_id", "gregorian_date", "prayer_name"]].isna().sum().sum())
    total_pk_nulls = wide_nulls + long_nulls
    results.append(
        {
            "check_name": "no_null_primary_keys",
            "passed": total_pk_nulls == 0,
            "failing_rows": total_pk_nulls,
            "details": f"Null PK cells: {wide_nulls} (wide) + {long_nulls} (long) = {total_pk_nulls}.",
        }
    )

    # 7. long_wide_row_ratio
    expected_long = 6 * len(daily_df)
    ratio_diff = abs(len(long_df) - expected_long)
    results.append(
        {
            "check_name": "long_wide_row_ratio",
            "passed": len(long_df) == expected_long,
            "failing_rows": ratio_diff,
            "details": f"Long rows ({len(long_df):,}) vs 6 * wide rows ({expected_long:,}).",
        }
    )

    # 8. day_length_realistic_bounds
    bounds_fail = int(((daily_df["day_length_minutes"] < 540) | (daily_df["day_length_minutes"] > 900)).sum())
    results.append(
        {
            "check_name": "day_length_realistic_bounds",
            "passed": bounds_fail == 0,
            "failing_rows": bounds_fail,
            "details": f"Rows outside [540, 900] minutes: {bounds_fail} (min={daily_df['day_length_minutes'].min():.2f}, max={daily_df['day_length_minutes'].max():.2f}).",
        }
    )

    # 9. ramadan_flag_consistency
    ramadan_mismatch = int((daily_df["is_ramadan"].astype(bool) != (daily_df["hijri_month"].astype(int) == 9)).sum())
    results.append(
        {
            "check_name": "ramadan_flag_consistency",
            "passed": ramadan_mismatch == 0,
            "failing_rows": ramadan_mismatch,
            "details": f"Rows where is_ramadan != (hijri_month == 9): {ramadan_mismatch}.",
        }
    )

    # 10. raw_to_final_reconciliation
    reconciled = raw_aladhan_rows == (len(daily_df) + rejected_aladhan_rows)
    diff = abs(raw_aladhan_rows - (len(daily_df) + rejected_aladhan_rows))
    results.append(
        {
            "check_name": "raw_to_final_reconciliation",
            "passed": reconciled,
            "failing_rows": diff,
            "details": f"Raw AlAdhan ({raw_aladhan_rows:,}) == final ({len(daily_df):,}) + rejected ({rejected_aladhan_rows}).",
        }
    )

    # 11. geonames_source_reconciliation
    results.append(
        check_geonames_reconciliation(
            raw_rows=raw_geonames_rows,
            selected_rows=selected_geonames_rows,
            scope_excluded_rows=scope_excluded_geonames_rows,
            rejected_rows=rejected_geonames_rows,
        )
    )

    return results


def _build_data_dictionary(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Generate data_dictionary.csv rows across all published final tables."""
    rows: list[dict[str, Any]] = []
    for table_name, df in tables.items():
        for col in df.columns:
            non_null = df[col].dropna()
            example = str(non_null.iloc[0]) if not non_null.empty else ""
            rows.append(
                {
                    "table": table_name,
                    "column": col,
                    "dtype": str(df[col].dtype),
                    "nullable": bool(df[col].isna().any()),
                    "description": COLUMN_DESCRIPTIONS.get(col, f"{col} column in {table_name}"),
                    "example": example,
                }
            )
    return pd.DataFrame(rows)


def run_validation() -> None:
    """Execute Stage 6 validation gates, write validation_report.md, and publish to data/final/."""
    cfg = load_config()
    ensure_directories(cfg)
    logger = setup_logger(cfg, "validation")
    root = get_project_root()

    interim_dir = root / cfg["paths"]["interim_dir"]
    daily_df = pd.read_csv(interim_dir / "daily_calendar_integrated.csv", dtype={"city_id": str, "gregorian_date": str})
    long_df = pd.read_csv(interim_dir / "prayer_times_long_integrated.csv", dtype={"city_id": str, "gregorian_date": str})
    hmatch_df = pd.read_csv(interim_dir / "holiday_matching_report.csv", dtype={"holiday_date": str})

    manifest_df = pd.read_csv(root / cfg["paths"]["manifest_path"])
    aladhan_manifest = manifest_df[manifest_df["file"].str.contains("aladhan_cache/", na=False)]
    raw_aladhan_rows = int(aladhan_manifest["rows"].sum())

    rej_path = root / cfg["paths"]["rejected_dir"] / "aladhan_rejected.csv"
    rejected_aladhan_rows = len(pd.read_csv(rej_path)) if rej_path.exists() else 0

    geonames_manifest = manifest_df[manifest_df["file"].str.endswith("geonames_EG.txt", na=False)]
    raw_geonames_rows = int(geonames_manifest["rows"].sum())
    cities_path = interim_dir / "cities_clean.csv"
    selected_geonames_rows = len(pd.read_csv(cities_path)) if cities_path.exists() else 0
    excl_path = interim_dir / "geonames_scope_excluded.csv"
    scope_excluded_geonames_rows = len(pd.read_csv(excl_path)) if excl_path.exists() else 0
    geo_rej_path = root / cfg["paths"]["rejected_dir"] / "geonames_rejected.csv"
    rejected_geonames_rows = len(pd.read_csv(geo_rej_path)) if geo_rej_path.exists() else 0

    checks = _run_checks(
        cfg,
        daily_df,
        long_df,
        raw_aladhan_rows,
        rejected_aladhan_rows,
        raw_geonames_rows=raw_geonames_rows,
        selected_geonames_rows=selected_geonames_rows,
        scope_excluded_geonames_rows=scope_excluded_geonames_rows,
        rejected_geonames_rows=rejected_geonames_rows,
    )

    # Write reports/validation_report.md
    passed_count = sum(1 for c in checks if c["passed"])
    report_lines = [
        "# Validation Gate Report (Stage 6)",
        "",
        f"**Summary**: **{passed_count} / {len(checks)}** automated checks passed.",
        "",
        "| # | Check Name | Status | Failing Rows | Details |",
        "|---:|---|---|---:|---|",
    ]
    for idx, c in enumerate(checks, start=1):
        status = "PASS" if c["passed"] else "FAIL"
        report_lines.append(f"| {idx} | `{c['check_name']}` | **{status}** | {c['failing_rows']} | {c['details']} |")

    report_path = root / cfg["paths"]["reports_dir"] / "validation_report.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    logger.info("Generated %s (%d/%d checks passed)", report_path.relative_to(root), passed_count, len(checks))

    failed = [c for c in checks if not c["passed"]]
    if failed:
        names = ", ".join(c["check_name"] for c in failed)
        logger.error("Validation gates failed: %s", names)
        raise ValueError(f"Validation failed on checks: {names}")

    # Publish final deliverables to data/final/
    final_dir = root / cfg["paths"]["final_dir"]
    daily_df.to_csv(final_dir / "daily_calendar.csv", index=False, encoding="utf-8")
    long_df.to_csv(final_dir / "prayer_times_long.csv", index=False, encoding="utf-8")
    hmatch_df.to_csv(final_dir / "holiday_matching_report.csv", index=False, encoding="utf-8")

    data_dict_df = _build_data_dictionary(
        {
            "daily_calendar": daily_df,
            "prayer_times_long": long_df,
            "holiday_matching_report": hmatch_df,
        }
    )
    data_dict_df.to_csv(final_dir / "data_dictionary.csv", index=False, encoding="utf-8")

    logger.info(
        "Published final datasets to %s (daily_calendar=%d, prayer_times_long=%d, holiday_matching_report=%d, data_dictionary=%d)",
        final_dir.relative_to(root),
        len(daily_df),
        len(long_df),
        len(hmatch_df),
        len(data_dict_df),
    )


if __name__ == "__main__":
    run_validation()
