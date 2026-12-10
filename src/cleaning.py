"""Stage 3: Per-Source Cleaning, Rejected Rows Routing, and Cleaning Changelog."""

from __future__ import annotations

import difflib
import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from src.profiling import (
    _city_slug,
    _load_aladhan_raw,
    _load_geonames_raw,
    _load_geonames_top_cities,
    _parse_wikipedia_tables,
)
from src.utils import (
    ensure_directories,
    get_project_root,
    load_config,
    setup_logger,
    verify_manifest,
)

ARABIC_TOKEN_RE = re.compile(r"^[\u0621-\u064A][\u0621-\u064A\s\-]+$")
ARABIC_FALLBACK_RE = re.compile(r"[\u0600-\u06FF][\u0600-\u06FF\s\-]*")
TZ_BRACKET_RE = re.compile(r"\s*\(([^)]*)\)")
FOOTNOTE_RE = re.compile(r"\[[^\]]+\]")
PRAYER_COLS = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]


def _extract_arabic_name(alternatenames: str) -> str:
    """Extract a clean Arabic city name from GeoNames comma-separated alternatenames."""
    if not alternatenames:
        return ""
    tokens = [tok.strip() for tok in str(alternatenames).split(",") if tok.strip()]
    standard_tokens = [tok for tok in tokens if ARABIC_TOKEN_RE.match(tok)]
    if standard_tokens:
        # Prefer formal Arabic definite article form (e.g. القاهرة, الإسكندرية) when present
        al_tokens = [tok for tok in standard_tokens if tok.startswith("ال") or tok.startswith("الإ")]
        return al_tokens[0] if al_tokens else standard_tokens[0]
    match = ARABIC_FALLBACK_RE.search(str(alternatenames))
    return match.group(0).strip() if match else ""


def _orthodox_easter_gregorian(year: int) -> date:
    """Compute Orthodox Easter Sunday in the Gregorian calendar (Meeus Julian algorithm)."""
    a = year % 4
    b = year % 7
    c = year % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month = (d + e + 114) // 31
    day = ((d + e + 114) % 31) + 1
    julian_easter = date(year, month, day)
    # 1900-2099 Gregorian-Julian offset is +13 days
    return julian_easter + timedelta(days=13)


def _add_changelog(
    changelog: list[dict[str, Any]],
    step: str,
    source: str,
    column: str,
    rule: str,
    rows_affected: int,
    before_example: Any,
    after_example: Any,
) -> None:
    """Append a structured entry to the cleaning changelog."""
    changelog.append(
        {
            "step": step,
            "source": source,
            "column": column,
            "rule": rule,
            "rows_affected": int(rows_affected),
            "before_example": str(before_example),
            "after_example": str(after_example),
        }
    )


def clean_geonames(
    cfg: dict[str, Any],
    changelog: list[dict[str, Any]],
    logger: Any,
) -> tuple[pd.DataFrame, int, int, int]:
    """Clean top N GeoNames cities, route invalid records, and audit scope exclusions."""
    root = get_project_root()
    raw_df = _load_geonames_raw(cfg)
    raw_rows = len(raw_df)

    # 1. Identify actual data-quality failures (do not classify valid out-of-scope rows as failures)
    lat_num = pd.to_numeric(raw_df["latitude"], errors="coerce")
    lon_num = pd.to_numeric(raw_df["longitude"], errors="coerce")
    pop_num = pd.to_numeric(raw_df["population"], errors="coerce")
    target_cc = str(cfg["scope"]["country_code"])

    reject_reasons = pd.Series("", index=raw_df.index, dtype=object)
    missing_id_mask = raw_df["geonameid"].isna() | (raw_df["geonameid"].astype(str).str.strip() == "")
    reject_reasons.loc[missing_id_mask] = "missing_geonameid"

    missing_name_mask = (raw_df["asciiname"].isna() | (raw_df["asciiname"].astype(str).str.strip() == "")) & (
        reject_reasons == ""
    )
    reject_reasons.loc[missing_name_mask] = "missing_asciiname"

    invalid_coords_mask = (
        lat_num.isna() | lon_num.isna() | (lat_num < -90) | (lat_num > 90) | (lon_num < -180) | (lon_num > 180)
    ) & (reject_reasons == "")
    reject_reasons.loc[invalid_coords_mask] = "invalid_coordinates"

    invalid_pop_mask = (pop_num.isna() | (pop_num < 0)) & (reject_reasons == "")
    reject_reasons.loc[invalid_pop_mask] = "invalid_population"

    wrong_cc_mask = (raw_df["country_code"].astype(str) != target_cc) & (reject_reasons == "")
    reject_reasons.loc[wrong_cc_mask] = "unexpected_country_code"

    rejected_mask = reject_reasons != ""
    rejected_df = raw_df.loc[rejected_mask].copy()
    rejected_df["reject_reason"] = reject_reasons.loc[rejected_mask]

    valid_df = raw_df.loc[~rejected_mask].copy()
    valid_df["population_num"] = pop_num.loc[~rejected_mask].astype(int)

    # 2. Separate valid out-of-scope records from selected top-N cities
    non_p_mask = valid_df["feature_class"] != "P"
    non_p_excluded = valid_df.loc[non_p_mask].copy()
    non_p_excluded["exclusion_reason"] = "non_populated_feature_class"

    p_df = valid_df.loc[~non_p_mask].sort_values(
        ["population_num", "geonameid"], ascending=[False, True], kind="mergesort"
    )
    dup_name_mask = p_df.duplicated(subset=["asciiname"], keep="first")
    dup_excluded = p_df.loc[dup_name_mask].copy()
    dup_excluded["exclusion_reason"] = "duplicate_asciiname_lower_population"

    dedup_p_df = p_df.loc[~dup_name_mask].reset_index(drop=True)
    top_n = int(cfg["scope"].get("top_n_cities", 5))
    geo_top_df = dedup_p_df.iloc[:top_n].copy()
    outside_top_excluded = dedup_p_df.iloc[top_n:].copy()
    outside_top_excluded["exclusion_reason"] = "outside_top_n_population"

    excluded_cols = [
        "geonameid",
        "name",
        "asciiname",
        "feature_class",
        "feature_code",
        "country_code",
        "population",
        "latitude",
        "longitude",
        "timezone",
        "exclusion_reason",
    ]
    excluded_df = pd.concat(
        [non_p_excluded[excluded_cols], dup_excluded[excluded_cols], outside_top_excluded[excluded_cols]],
        ignore_index=True,
    )

    before_alt = str(geo_top_df["alternatenames"].iloc[0])[:60] + "..."
    arabic_names = geo_top_df["alternatenames"].apply(_extract_arabic_name)

    cities_clean = pd.DataFrame(
        {
            "city_id": geo_top_df["geonameid"].astype(str),
            "city_name": geo_top_df["asciiname"].astype(str),
            "arabic_name": arabic_names,
            "latitude": pd.to_numeric(geo_top_df["latitude"], errors="coerce"),
            "longitude": pd.to_numeric(geo_top_df["longitude"], errors="coerce"),
            "population": geo_top_df["population_num"].astype(int),
            "timezone": geo_top_df["timezone"].astype(str),
        }
    )

    _add_changelog(
        changelog,
        step="3.1a",
        source="geonames",
        column="feature_class,population,asciiname",
        rule=(
            f"Reconcile all {raw_rows} EG.txt records: select top {len(cities_clean)} populated places "
            f"(feature_class=='P', deduplicated asciiname), route {len(excluded_df)} valid out-of-scope "
            f"records to geonames_scope_excluded.csv, and route {len(rejected_df)} invalid records to geonames_rejected.csv"
        ),
        rows_affected=raw_rows,
        before_example=f"{raw_rows} raw EG.txt records",
        after_example=f"{len(cities_clean)} selected + {len(excluded_df)} scope_excluded + {len(rejected_df)} rejected",
    )
    _add_changelog(
        changelog,
        step="3.1b",
        source="geonames",
        column="arabic_name",
        rule="Extract Arabic city name from alternatenames via Unicode Arabic regex",
        rows_affected=int((cities_clean["arabic_name"] != "").sum()),
        before_example=before_alt,
        after_example=cities_clean["arabic_name"].iloc[0],
    )

    out_path = root / cfg["paths"]["interim_dir"] / "cities_clean.csv"
    excl_path = root / cfg["paths"]["interim_dir"] / "geonames_scope_excluded.csv"
    rej_path = root / cfg["paths"]["rejected_dir"] / "geonames_rejected.csv"
    cities_clean.to_csv(out_path, index=False, encoding="utf-8")
    excluded_df.to_csv(excl_path, index=False, encoding="utf-8")
    rejected_df.to_csv(rej_path, index=False, encoding="utf-8")

    logger.info(
        "GeoNames reconciliation: raw_rows=%d, selected_rows=%d, scope_excluded_rows=%d, rejected_rows=%d -> %s",
        raw_rows,
        len(cities_clean),
        len(excluded_df),
        len(rejected_df),
        out_path.relative_to(root),
    )
    return cities_clean, raw_rows, len(excluded_df), len(rejected_df)


def clean_aladhan(
    cfg: dict[str, Any],
    cities_clean: pd.DataFrame,
    changelog: list[dict[str, Any]],
    logger: Any,
) -> tuple[pd.DataFrame, int, int]:
    """Clean AlAdhan flattened table, strip timezone suffixes, and route rejected rows."""
    root = get_project_root()
    # Re-load raw top-5 city metadata for _load_aladhan_raw
    geo_top_df, _ = _load_geonames_top_cities(cfg)
    raw_df = _load_aladhan_raw(cfg, geo_top_df)
    raw_rows = len(raw_df)

    df = raw_df.copy()

    # Standardize Gregorian & Hijri dates
    before_greg = str(df["gregorian_date_raw"].iloc[0])
    parsed_greg = pd.to_datetime(df["gregorian_date_raw"], format="%d-%m-%Y", errors="coerce")
    df["gregorian_date"] = parsed_greg.dt.strftime("%Y-%m-%d")

    df["hijri_day"] = pd.to_numeric(df["hijri_day"], errors="coerce")
    df["hijri_month"] = pd.to_numeric(df["hijri_month"], errors="coerce")
    df["hijri_year"] = pd.to_numeric(df["hijri_year"], errors="coerce")
    df["hijri_date"] = df.apply(
        lambda r: f"{int(r['hijri_year']):04d}-{int(r['hijri_month']):02d}-{int(r['hijri_day']):02d}"
        if pd.notna(r["hijri_year"]) and pd.notna(r["hijri_month"]) and pd.notna(r["hijri_day"])
        else pd.NA,
        axis=1,
    )

    _add_changelog(
        changelog,
        step="3.2a",
        source="aladhan",
        column="gregorian_date",
        rule="Parse DD-MM-YYYY and standardize to ISO YYYY-MM-DD",
        rows_affected=int(parsed_greg.notna().sum()),
        before_example=before_greg,
        after_example=str(df["gregorian_date"].iloc[0]),
    )

    # Extract timezone label from Fajr and strip bracketed suffix from all prayer times
    before_fajr = str(df["Fajr"].iloc[0])
    df["raw_tz_label"] = df["Fajr"].astype(str).str.extract(TZ_BRACKET_RE, expand=False)
    for col in PRAYER_COLS:
        df[col] = df[col].astype(str).str.replace(TZ_BRACKET_RE, "", regex=True).str.strip()

    _add_changelog(
        changelog,
        step="3.2b",
        source="aladhan",
        column="Fajr..Isha,raw_tz_label",
        rule=r"Extract bracketed timezone label into raw_tz_label and strip \s*\([^)]*\) from prayer times",
        rows_affected=len(df),
        before_example=before_fajr,
        after_example=f"{df['Fajr'].iloc[0]} (raw_tz_label={df['raw_tz_label'].iloc[0]})",
    )

    # Identify invalid or duplicate rows
    reject_reasons = pd.Series("", index=df.index, dtype=object)
    invalid_date_mask = df["gregorian_date"].isna()
    reject_reasons.loc[invalid_date_mask] = "invalid_gregorian_date"

    dup_mask = df.duplicated(subset=["city_id", "gregorian_date"], keep="first") & ~invalid_date_mask
    reject_reasons.loc[dup_mask] = "duplicate_city_date"

    missing_prayer_mask = df[PRAYER_COLS].isna().any(axis=1) & (reject_reasons == "")
    reject_reasons.loc[missing_prayer_mask] = "missing_prayer_time"

    rejected_mask = reject_reasons != ""
    rejected_df = df.loc[rejected_mask].copy()
    rejected_df["reject_reason"] = reject_reasons.loc[rejected_mask]

    clean_cols = [
        "city_id",
        "city_name",
        "gregorian_date",
        "hijri_date",
        "hijri_day",
        "hijri_month",
        "hijri_month_name",
        "hijri_year",
        "raw_tz_label",
        *PRAYER_COLS,
    ]
    clean_df = df.loc[~rejected_mask, clean_cols].copy()
    clean_df["hijri_day"] = clean_df["hijri_day"].astype(int)
    clean_df["hijri_month"] = clean_df["hijri_month"].astype(int)
    clean_df["hijri_year"] = clean_df["hijri_year"].astype(int)

    # Check calendar completeness per city
    years = cfg["scope"]["years"]
    expected_dates = set(
        pd.date_range(f"{min(years)}-01-01", f"{max(years)}-12-31", freq="D").strftime("%Y-%m-%d")
    )
    for _, city in cities_clean.iterrows():
        cid = str(city["city_id"])
        cname = str(city["city_name"])
        actual_dates = set(clean_df.loc[clean_df["city_id"] == cid, "gregorian_date"])
        missing_days = sorted(expected_dates - actual_dates)
        if missing_days:
            logger.warning("City %s (%s) missing %d calendar days: %s", cname, cid, len(missing_days), missing_days[:5])

    _add_changelog(
        changelog,
        step="3.2c",
        source="aladhan",
        column="(city_id,gregorian_date)",
        rule="Deduplicate and validate calendar dates & prayer times; route failures to aladhan_rejected.csv",
        rows_affected=len(rejected_df),
        before_example=f"{raw_rows} raw rows",
        after_example=f"{len(clean_df)} clean + {len(rejected_df)} rejected",
    )

    clean_path = root / cfg["paths"]["interim_dir"] / "aladhan_clean.csv"
    rej_path = root / cfg["paths"]["rejected_dir"] / "aladhan_rejected.csv"
    clean_df.to_csv(clean_path, index=False, encoding="utf-8")
    rejected_df.reindex(columns=[*clean_cols, "reject_reason"]).to_csv(rej_path, index=False, encoding="utf-8")

    logger.info(
        "AlAdhan reconciliation: raw_rows=%d, clean_rows=%d, rejected_rows=%d (sum=%d)",
        raw_rows,
        len(clean_df),
        len(rejected_df),
        len(clean_df) + len(rejected_df),
    )
    return clean_df, raw_rows, len(rejected_df)


def _clean_text(val: Any) -> str:
    """Strip Wikipedia footnote markers and normalize whitespace."""
    if pd.isna(val):
        return ""
    cleaned = FOOTNOTE_RE.sub("", str(val))
    return re.sub(r"\s+", " ", cleaned).strip()


def normalize_match_text(text: str) -> str:
    """Normalize text for fuzzy string comparison (lowercase, alphanumeric + spaces)."""
    cleaned = FOOTNOTE_RE.sub("", str(text))
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def score_fuzzy_match(
    left: str,
    right: str,
    threshold: float = 0.85,
    review_floor: float = 0.55,
) -> tuple[float, str]:
    """Compute SequenceMatcher similarity on normalized strings and classify decision."""
    norm_left = normalize_match_text(left)
    norm_right = normalize_match_text(right)
    score = round(difflib.SequenceMatcher(None, norm_left, norm_right).ratio(), 4)
    if score >= threshold:
        decision = "match"
    elif score >= review_floor:
        decision = "review"
    else:
        decision = "reject"
    return score, decision


def generate_fuzzy_match_review(
    cfg: dict[str, Any],
    cities_clean: pd.DataFrame,
    logger: Any,
) -> pd.DataFrame:
    """Generate reports/fuzzy_match_review.csv for city and holiday name matching."""
    root = get_project_root()
    threshold = float(cfg.get("cleaning", {}).get("fuzzy_match_threshold", 0.85))
    cache_dir = root / cfg["sources"]["aladhan"]["cache_dir"]

    rows: list[dict[str, Any]] = []

    # 1. City names: GeoNames asciiname vs. AlAdhan cache slug
    for _, city in cities_clean.iterrows():
        city_name = str(city["city_name"])
        slug = _city_slug(city_name).replace("_", " ")
        score, decision = score_fuzzy_match(city_name, slug, threshold=threshold)
        rows.append(
            {
                "domain": "city_name",
                "source_a": "GeoNames",
                "candidate_a": city_name,
                "source_b": "AlAdhan_cache",
                "candidate_b": slug,
                "similarity_score": score,
                "threshold": threshold,
                "decision": decision,
                "resolution_note": f"Deterministic slug match to city_id={city['city_id']}",
            }
        )

    # 2. Holiday names: Wikipedia movable holidays vs. AlAdhan Hijri holidays
    aladhan_holidays_set: set[str] = set()
    for json_path in sorted(cache_dir.glob("*.json")):
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        for day_entry in payload.get("data", []):
            for h in day_entry.get("date", {}).get("hijri", {}).get("holidays", []):
                if h:
                    aladhan_holidays_set.add(str(h))
    aladhan_holidays = sorted(aladhan_holidays_set)

    _, movable_df = _parse_wikipedia_tables(cfg)
    for _, hrow in movable_df.iterrows():
        wiki_name = _clean_text(hrow["English name"])
        best_candidate = ""
        best_score = -1.0
        best_decision = "reject"
        for ah in aladhan_holidays:
            sc, dec = score_fuzzy_match(wiki_name, ah, threshold=threshold)
            if sc > best_score:
                best_score = sc
                best_candidate = ah
                best_decision = dec

        name_lower = wiki_name.lower()
        if "sham el nessim" in name_lower:
            note = "Coptic movable holiday; resolved deterministically via Meeus Orthodox Easter + 1 day"
        elif "prophet" in name_lower:
            note = "Lexical mismatch (English vs Arabic transliteration); resolved via Hijri rule 12 Rabi' al-Awwal"
        elif "islamic new year" in name_lower:
            note = "Not labeled in AlAdhan holidays list; resolved deterministically via Hijri rule 1 Muharram"
        else:
            note = "Auto-matched above threshold; resolved via AlAdhan Hijri calendar dates"

        rows.append(
            {
                "domain": "holiday_name",
                "source_a": "Wikipedia",
                "candidate_a": wiki_name,
                "source_b": "AlAdhan_hijri_holidays",
                "candidate_b": best_candidate,
                "similarity_score": best_score,
                "threshold": threshold,
                "decision": best_decision,
                "resolution_note": note,
            }
        )

    review_df = pd.DataFrame(rows)
    out_path = root / cfg["paths"]["reports_dir"] / "fuzzy_match_review.csv"
    review_df.to_csv(out_path, index=False, encoding="utf-8")
    logger.info("Wrote %s with %d candidate pairs (threshold=%.2f).", out_path.relative_to(root), len(review_df), threshold)
    return review_df


def clean_wikipedia_holidays(
    cfg: dict[str, Any],
    aladhan_clean: pd.DataFrame,
    changelog: list[dict[str, Any]],
    logger: Any,
) -> tuple[pd.DataFrame, int, int, int]:
    """Clean fixed and movable Wikipedia holidays and resolve exact 2023-2025 dates offline."""
    root = get_project_root()
    fixed_df, movable_df = _parse_wikipedia_tables(cfg)
    raw_table_rows = len(fixed_df) + len(movable_df)
    years: list[int] = [int(y) for y in cfg["scope"]["years"]]

    # Build offline Hijri (month, day) -> sorted list of Gregorian dates from cached AlAdhan
    hijri_lookup = (
        aladhan_clean[["gregorian_date", "hijri_year", "hijri_month", "hijri_day"]]
        .drop_duplicates()
        .sort_values("gregorian_date")
    )

    # Clean footnote markers
    before_name = str(fixed_df["English name"].iloc[1])
    for df_part in (fixed_df, movable_df):
        for col in ["Date", "English name", "Arabic name", "Description"]:
            df_part[col] = df_part[col].apply(_clean_text)

    _add_changelog(
        changelog,
        step="3.3a",
        source="wikipedia",
        column="English name,Date,Description",
        rule=r"Strip Wikipedia footnote markers \[[^\]]+\] and normalize whitespace",
        rows_affected=raw_table_rows,
        before_example=before_name,
        after_example=fixed_df["English name"].iloc[1],
    )

    expanded_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []

    # 1. Expand fixed-date holidays across [2023, 2024, 2025]
    for _, row in fixed_df.iterrows():
        raw_date_str = row["Date"]
        for yr in years:
            parsed = pd.to_datetime(f"{raw_date_str} {yr}", format="%B %d %Y", errors="coerce")
            if pd.isna(parsed):
                rejected_rows.append(
                    {
                        "holiday_date": pd.NA,
                        "holiday_name": row["English name"],
                        "arabic_name": row["Arabic name"],
                        "holiday_type": "fixed",
                        "raw_date_text": raw_date_str,
                        "hijri_rule": "",
                        "description": row["Description"],
                        "reject_reason": f"unparseable_fixed_date:{raw_date_str}",
                    }
                )
            else:
                expanded_rows.append(
                    {
                        "holiday_date": parsed.strftime("%Y-%m-%d"),
                        "holiday_name": row["English name"],
                        "arabic_name": row["Arabic name"],
                        "holiday_type": "fixed",
                        "raw_date_text": raw_date_str,
                        "hijri_rule": "",
                        "description": row["Description"],
                    }
                )

    # 2. Resolve movable holidays offline
    hijri_rules: list[tuple[str, list[tuple[int, int]], str]] = [
        ("islamic new year", [(1, 1)], "1 Muharram"),
        ("prophet", [(3, 12)], "12 Rabi' al-Awwal"),
        ("eid al-fitr", [(10, 1), (10, 2), (10, 3)], "1-3 Shawwal"),
        ("eid al-adha", [(12, 10), (12, 11), (12, 12), (12, 13)], "10-13 Dhu al-Hijjah"),
    ]

    for _, row in movable_df.iterrows():
        name_lower = row["English name"].lower()
        raw_date_str = row["Date"]

        if "sham el nessim" in name_lower:
            for yr in years:
                easter_sun = _orthodox_easter_gregorian(yr)
                sham_el_nessim = easter_sun + timedelta(days=1)
                expanded_rows.append(
                    {
                        "holiday_date": sham_el_nessim.strftime("%Y-%m-%d"),
                        "holiday_name": row["English name"],
                        "arabic_name": row["Arabic name"],
                        "holiday_type": "movable_coptic",
                        "raw_date_text": raw_date_str,
                        "hijri_rule": "Monday after Orthodox Easter",
                        "description": row["Description"],
                    }
                )
            continue

        matched_rule = None
        for key, pairs, label in hijri_rules:
            if key in name_lower:
                matched_rule = (pairs, label)
                break

        if matched_rule is None:
            rejected_rows.append(
                {
                    "holiday_date": pd.NA,
                    "holiday_name": row["English name"],
                    "arabic_name": row["Arabic name"],
                    "holiday_type": "movable_hijri",
                    "raw_date_text": raw_date_str,
                    "hijri_rule": "",
                    "description": row["Description"],
                    "reject_reason": "unmapped_movable_holiday",
                }
            )
            continue

        pairs, label = matched_rule
        for day_offset, (h_month, h_day) in enumerate(pairs, start=1):
            hits = hijri_lookup[
                (hijri_lookup["hijri_month"] == h_month) & (hijri_lookup["hijri_day"] == h_day)
            ]
            if hits.empty:
                rejected_rows.append(
                    {
                        "holiday_date": pd.NA,
                        "holiday_name": row["English name"],
                        "arabic_name": row["Arabic name"],
                        "holiday_type": "movable_hijri",
                        "raw_date_text": raw_date_str,
                        "hijri_rule": f"{h_day}/{h_month}",
                        "description": row["Description"],
                        "reject_reason": "hijri_date_not_in_2023_2025_window",
                    }
                )
                continue

            for _, hit in hits.iterrows():
                day_suffix = f" (Day {day_offset})" if len(pairs) > 1 else ""
                expanded_rows.append(
                    {
                        "holiday_date": hit["gregorian_date"],
                        "holiday_name": f"{row['English name']}{day_suffix}",
                        "arabic_name": row["Arabic name"],
                        "holiday_type": "movable_hijri",
                        "raw_date_text": raw_date_str,
                        "hijri_rule": f"{h_day}/{h_month} AH ({hit['hijri_year']})",
                        "description": row["Description"],
                    }
                )

    logger.warning(
        "Hijri-to-Gregorian resolution uses AlAdhan HJCoSA tabular calendar; "
        "official Egyptian moon-sighting holiday dates may differ by +/- 1 day."
    )

    clean_df = pd.DataFrame(expanded_rows).sort_values(["holiday_date", "holiday_name"]).reset_index(drop=True)
    rej_cols = [
        "holiday_date",
        "holiday_name",
        "arabic_name",
        "holiday_type",
        "raw_date_text",
        "hijri_rule",
        "description",
        "reject_reason",
    ]
    rejected_df = pd.DataFrame(rejected_rows, columns=rej_cols)

    expanded_total = len(clean_df) + len(rejected_df)
    _add_changelog(
        changelog,
        step="3.3b",
        source="wikipedia",
        column="holiday_date",
        rule="Expand 7 fixed + 5 movable Wikipedia rows across 2023-2025 (offline Orthodox Easter + AlAdhan Hijri lookup)",
        rows_affected=expanded_total,
        before_example=f"{raw_table_rows} raw table rows (e.g. '1-3 Shawwal')",
        after_example=f"{len(clean_df)} resolved dates + {len(rejected_df)} rejected",
    )

    clean_path = root / cfg["paths"]["interim_dir"] / "holidays_clean.csv"
    rej_path = root / cfg["paths"]["rejected_dir"] / "holidays_rejected.csv"
    clean_df.to_csv(clean_path, index=False, encoding="utf-8")
    rejected_df.to_csv(rej_path, index=False, encoding="utf-8")

    logger.info(
        "Wikipedia holidays reconciliation: raw_table_rows=%d -> expanded_rows=%d, clean_rows=%d, rejected_rows=%d (sum=%d)",
        raw_table_rows,
        expanded_total,
        len(clean_df),
        len(rejected_df),
        len(clean_df) + len(rejected_df),
    )
    return clean_df, raw_table_rows, expanded_total, len(rejected_df)


def run_cleaning() -> None:
    """Execute Stage 3 per-source cleaning, rejection routing, and changelog generation."""
    cfg = load_config()
    ensure_directories(cfg)
    logger = setup_logger(cfg, "cleaning")
    root = get_project_root()

    logger.info("Verifying raw manifest SHA-256 hashes before cleaning...")
    verify_manifest(cfg, logger)

    changelog: list[dict[str, Any]] = []

    cities_clean, geo_raw, geo_excluded, geo_rej = clean_geonames(cfg, changelog, logger)
    aladhan_clean, aladhan_raw, aladhan_rej = clean_aladhan(cfg, cities_clean, changelog, logger)
    holidays_clean, wiki_raw_table, wiki_expanded, wiki_rej = clean_wikipedia_holidays(
        cfg, aladhan_clean, changelog, logger
    )
    generate_fuzzy_match_review(cfg, cities_clean, logger)

    # Assertions for strict row count reconciliation
    assert geo_raw == len(cities_clean) + geo_excluded + geo_rej
    assert aladhan_raw == len(aladhan_clean) + aladhan_rej
    assert wiki_expanded == len(holidays_clean) + wiki_rej

    changelog_path = root / cfg["paths"]["reports_dir"] / "cleaning_changelog.csv"
    pd.DataFrame(changelog).to_csv(changelog_path, index=False, encoding="utf-8")
    logger.info("Wrote %s with %d entries.", changelog_path.relative_to(root), len(changelog))
    logger.info(
        "Stage 3 complete | GeoNames: %d=%d+%d+%d | AlAdhan: %d=%d+%d | Wikipedia: %d raw -> %d expanded = %d+%d",
        geo_raw,
        len(cities_clean),
        geo_excluded,
        geo_rej,
        aladhan_raw,
        len(aladhan_clean),
        aladhan_rej,
        wiki_raw_table,
        wiki_expanded,
        len(holidays_clean),
        wiki_rej,
    )


if __name__ == "__main__":
    run_cleaning()
