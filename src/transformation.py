"""Stage 4: Date Parsing, Africa/Cairo -> UTC/DST Conversion, Derived Features, and Wide-to-Long Reshaping."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from src.utils import ensure_directories, get_project_root, load_config, setup_logger

PRAYER_COLS = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]
PRAYER_ORDER = {name: idx for idx, name in enumerate(PRAYER_COLS, start=1)}


def _to_utc_components(
    date_str: str,
    time_str: str,
    cairo_tz: ZoneInfo,
    utc_tz: ZoneInfo,
    logger: Any,
    col_name: str,
    city_name: str,
) -> tuple[pd.Timestamp | pd.NaT, str, str]:
    """Convert local Africa/Cairo date + HH:MM into UTC Timestamp, ISO-8601 string, and HH:MM."""
    try:
        naive_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    except ValueError:
        logger.warning("Invalid date/time for %s (%s): %s %s", city_name, col_name, date_str, time_str)
        return pd.NaT, "", ""

    dt0 = naive_dt.replace(tzinfo=cairo_tz, fold=0)
    dt1 = naive_dt.replace(tzinfo=cairo_tz, fold=1)
    if dt0.utcoffset() != dt1.utcoffset():
        logger.warning(
            "Ambiguous DST time for %s (%s) on %s %s (offsets %s vs %s); using fold=0.",
            city_name,
            col_name,
            date_str,
            time_str,
            dt0.utcoffset(),
            dt1.utcoffset(),
        )

    utc_dt = dt0.astimezone(utc_tz)
    roundtrip = utc_dt.astimezone(cairo_tz).replace(tzinfo=None)
    if roundtrip != naive_dt:
        logger.warning(
            "Nonexistent DST time for %s (%s) on %s %s; adjusted to %s.",
            city_name,
            col_name,
            date_str,
            time_str,
            roundtrip.strftime("%H:%M"),
        )

    return pd.Timestamp(utc_dt), utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ"), utc_dt.strftime("%H:%M")


def _log_dst_transitions(dates: pd.Series, cairo_tz: ZoneInfo, logger: Any) -> list[tuple[str, str, str]]:
    """Detect and log exact Africa/Cairo UTC offset transitions across unique calendar dates."""
    unique_dates = sorted(dates.dropna().unique())
    prev_offset: str | None = None
    transitions: list[tuple[str, str, str]] = []

    for d_str in unique_dates:
        noon = datetime.strptime(f"{d_str} 12:00", "%Y-%m-%d %H:%M").replace(tzinfo=cairo_tz)
        offset_sec = int(noon.utcoffset().total_seconds())
        offset_str = f"+{offset_sec // 3600:02d}:{(offset_sec % 3600) // 60:02d}"
        if prev_offset is not None and offset_str != prev_offset:
            transitions.append((d_str, prev_offset, offset_str))
            logger.info("DST transition detected on %s: Africa/Cairo %s -> %s", d_str, prev_offset, offset_str)
        prev_offset = offset_str

    return transitions


def run_transformation() -> None:
    """Execute Stage 4 transformations and save wide & long interim datasets."""
    cfg = load_config()
    ensure_directories(cfg)
    logger = setup_logger(cfg, "transformation")
    root = get_project_root()

    in_path = root / cfg["paths"]["interim_dir"] / "aladhan_clean.csv"
    df = pd.read_csv(in_path, dtype={"city_id": str, "city_name": str, "gregorian_date": str, "hijri_date": str})
    logger.info("Loaded %d rows from %s", len(df), in_path.relative_to(root))

    cairo_tz = ZoneInfo(cfg["scope"]["target_timezone"])
    utc_tz = ZoneInfo(cfg["scope"]["output_timezone"])

    _log_dst_transitions(df["gregorian_date"], cairo_tz, logger)

    # Convert all 6 prayer times from Africa/Cairo to UTC
    utc_ts_cols: dict[str, pd.Series] = {}
    for col in PRAYER_COLS:
        converted = [
            _to_utc_components(d_str, t_str, cairo_tz, utc_tz, logger, col, c_name)
            for d_str, t_str, c_name in zip(df["gregorian_date"], df[col].astype(str), df["city_name"])
        ]
        utc_ts_cols[col] = pd.Series([c[0] for c in converted], index=df.index)
        df[f"{col}_utc"] = [c[1] for c in converted]
        df[f"{col}_utc_hhmm"] = [c[2] for c in converted]

    # Derived calendar & Hijri features
    greg_dt = pd.to_datetime(df["gregorian_date"], format="%Y-%m-%d", errors="coerce")
    invalid_dates = int(greg_dt.isna().sum())
    if invalid_dates:
        logger.warning("Found %d invalid gregorian_date values during transformation.", invalid_dates)

    df["weekday"] = greg_dt.dt.day_name()
    df["year"] = greg_dt.dt.year.astype(int)
    df["month"] = greg_dt.dt.month.astype(int)
    df["day"] = greg_dt.dt.day.astype(int)

    df["hijri_day"] = pd.to_numeric(df["hijri_day"], errors="raise").astype(int)
    df["hijri_month"] = pd.to_numeric(df["hijri_month"], errors="raise").astype(int)
    df["hijri_year"] = pd.to_numeric(df["hijri_year"], errors="raise").astype(int)
    df["hijri_month_name"] = df["hijri_month_name"].astype(str)
    df["is_ramadan"] = df["hijri_month"] == 9

    day_len_mins = (utc_ts_cols["Maghrib"] - utc_ts_cols["Sunrise"]).dt.total_seconds() / 60.0
    df["day_length_minutes"] = day_len_mins.round(2)
    df["day_length_hours"] = (df["day_length_minutes"] / 60.0).round(2)

    # Save wide transformed table
    wide_out = root / cfg["paths"]["interim_dir"] / "calendar_transformed.csv"
    df.to_csv(wide_out, index=False, encoding="utf-8")
    logger.info("Wrote %s (%d rows, %d columns)", wide_out.relative_to(root), len(df), len(df.columns))

    # Wide-to-long reshaping for all 6 prayers
    long_frames: list[pd.DataFrame] = []
    base_cols = [
        "city_id",
        "city_name",
        "gregorian_date",
        "year",
        "month",
        "day",
        "weekday",
        "hijri_date",
        "hijri_day",
        "hijri_month",
        "hijri_month_name",
        "hijri_year",
        "is_ramadan",
        "raw_tz_label",
    ]
    for prayer_name in PRAYER_COLS:
        part = df[base_cols].copy()
        part["prayer_name"] = prayer_name
        part["prayer_order"] = PRAYER_ORDER[prayer_name]
        part["local_time"] = df[prayer_name]
        part["utc_datetime"] = df[f"{prayer_name}_utc"]
        part["utc_time"] = df[f"{prayer_name}_utc_hhmm"]
        long_frames.append(part)

    long_df = (
        pd.concat(long_frames, ignore_index=True)
        .sort_values(["city_id", "gregorian_date", "prayer_order"])
        .reset_index(drop=True)
    )
    long_out = root / cfg["paths"]["interim_dir"] / "prayer_times_long.csv"
    long_df.to_csv(long_out, index=False, encoding="utf-8")
    logger.info("Wrote %s (%d rows, %d columns)", long_out.relative_to(root), len(long_df), len(long_df.columns))


if __name__ == "__main__":
    run_transformation()
