"""Stage 2: Offline Discovery, Profiling, and Data Quality Report."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
from bs4 import BeautifulSoup

from src.utils import (
    ensure_directories,
    get_project_root,
    load_config,
    setup_logger,
    verify_manifest,
)


def _load_geonames_raw(cfg: dict[str, Any]) -> pd.DataFrame:
    """Load the full GeoNames EG.txt snapshot offline."""
    root = get_project_root()
    txt_path = root / cfg["paths"]["raw_dir"] / cfg["sources"]["geonames"]["txt_filename"]
    cols = cfg["sources"]["geonames"]["columns"]

    return pd.read_csv(
        txt_path,
        sep="\t",
        header=None,
        names=cols,
        dtype=str,
        keep_default_na=False,
        na_values=[""],
    )


def _load_geonames_top_cities(cfg: dict[str, Any]) -> tuple[pd.DataFrame, int]:
    """Load GeoNames EG.txt offline and return (top_n_cities_df, total_geonames_rows)."""
    df = _load_geonames_raw(cfg)
    total_rows = len(df)
    df["population_num"] = pd.to_numeric(df["population"], errors="coerce").fillna(0).astype(int)

    top_n = int(cfg["scope"].get("top_n_cities", 5))
    top_df = (
        df[df["feature_class"] == "P"]
        .sort_values(["population_num", "geonameid"], ascending=[False, True], kind="mergesort")
        .drop_duplicates(subset=["asciiname"])
        .head(top_n)
        .drop(columns=["population_num"])
        .reset_index(drop=True)
    )
    return top_df, total_rows


def _city_slug(asciiname: str) -> str:
    """Convert city asciiname to the cache filename slug."""
    return asciiname.lower().replace("'", "").replace(" ", "_").replace("-", "_")


def _load_aladhan_raw(cfg: dict[str, Any], cities_df: pd.DataFrame) -> pd.DataFrame:
    """Load all cached AlAdhan monthly JSON files offline into a raw flat DataFrame."""
    root = get_project_root()
    cache_dir = root / cfg["sources"]["aladhan"]["cache_dir"]
    years = cfg["scope"]["years"]

    records: list[dict[str, Any]] = []
    for _, city in cities_df.iterrows():
        city_id = str(city["geonameid"])
        city_name = str(city["asciiname"])
        slug = _city_slug(city_name)

        for year in years:
            for month in range(1, 13):
                json_path = cache_dir / f"{slug}_{year}_{month:02d}.json"
                if not json_path.exists():
                    raise FileNotFoundError(f"Missing cached AlAdhan file: {json_path}")
                payload = json.loads(json_path.read_text(encoding="utf-8"))
                for day_entry in payload.get("data", []):
                    timings = day_entry.get("timings", {})
                    date_info = day_entry.get("date", {})
                    greg = date_info.get("gregorian", {})
                    hijri = date_info.get("hijri", {})
                    hijri_month = hijri.get("month", {})

                    records.append(
                        {
                            "city_id": city_id,
                            "city_name": city_name,
                            "gregorian_date_raw": greg.get("date"),
                            "hijri_date_raw": hijri.get("date"),
                            "hijri_day": hijri.get("day"),
                            "hijri_month": hijri_month.get("number"),
                            "hijri_month_name": hijri_month.get("en"),
                            "hijri_year": hijri.get("year"),
                            "Fajr": timings.get("Fajr"),
                            "Sunrise": timings.get("Sunrise"),
                            "Dhuhr": timings.get("Dhuhr"),
                            "Asr": timings.get("Asr"),
                            "Maghrib": timings.get("Maghrib"),
                            "Isha": timings.get("Isha"),
                        }
                    )
    return pd.DataFrame(records)


def _parse_wikipedia_tables(cfg: dict[str, Any]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse the fixed-date and movable holiday tables from cached Wikipedia HTML."""
    root = get_project_root()
    html_path = root / cfg["sources"]["wikipedia"]["cache_file"]
    soup = BeautifulSoup(html_path.read_text(encoding="utf-8"), "html.parser")
    wikitables = soup.find_all("table", class_="wikitable")
    if len(wikitables) < 2:
        raise ValueError(f"Expected at least 2 wikitables in Wikipedia HTML, found {len(wikitables)}")

    def _table_to_df(table_tag: Any, table_type: str) -> pd.DataFrame:
        rows_data: list[list[str]] = []
        headers: list[str] = []
        for idx, tr in enumerate(table_tag.find_all("tr")):
            cells = tr.find_all(["th", "td"])
            texts = [c.get_text(" ", strip=True) for c in cells]
            if idx == 0:
                headers = texts
            elif texts:
                rows_data.append(texts)
        df = pd.DataFrame(rows_data, columns=headers)
        df.replace("", pd.NA, inplace=True)
        df["table_type"] = table_type
        return df

    fixed_df = _table_to_df(wikitables[0], "fixed")
    movable_df = _table_to_df(wikitables[1], "movable")
    return fixed_df, movable_df


def _missing_summary_md(df: pd.DataFrame) -> str:
    """Build a markdown table of missing counts and percentages for a DataFrame."""
    lines = ["| Column | Missing Count | Missing % |", "|---|---:|---:|"]
    total = len(df)
    for col in df.columns:
        miss = int((df[col].isna() | (df[col].astype(str).str.strip() == "")).sum())
        pct = (miss / total * 100.0) if total > 0 else 0.0
        lines.append(f"| `{col}` | {miss} | {pct:.2f}% |")
    return "\n".join(lines)


def run_profiling() -> None:
    """Execute Stage 2 offline profiling and generate reports/data_quality_report.md."""
    cfg = load_config()
    ensure_directories(cfg)
    logger = setup_logger(cfg, "profiling")
    root = get_project_root()

    logger.info("Verifying raw manifest SHA-256 hashes before profiling...")
    verify_manifest(cfg, logger)

    # 1. GeoNames
    geo_raw_df = _load_geonames_raw(cfg)
    geo_total_rows = len(geo_raw_df)
    geo_top_df, _ = _load_geonames_top_cities(cfg)
    geo_pop_places = int((geo_raw_df["feature_class"] == "P").sum())
    geo_non_pop = geo_total_rows - geo_pop_places
    geo_unique_pop_names = int(geo_raw_df.loc[geo_raw_df["feature_class"] == "P", "asciiname"].nunique())
    geo_dup_pop_names = geo_pop_places - geo_unique_pop_names
    geo_outside_top_n = geo_unique_pop_names - len(geo_top_df)
    geo_scope_excluded = geo_non_pop + geo_dup_pop_names + geo_outside_top_n
    logger.info(
        "Profiled GeoNames: %d total rows (%d selected, %d scope-excluded).",
        geo_total_rows,
        len(geo_top_df),
        geo_scope_excluded,
    )

    # 2. AlAdhan
    aladhan_df = _load_aladhan_raw(cfg, geo_top_df)
    dup_count = int(aladhan_df.duplicated(subset=["city_id", "gregorian_date_raw"]).sum())
    parsed_dates = pd.to_datetime(aladhan_df["gregorian_date_raw"], format="%d-%m-%Y", errors="coerce")
    date_min = parsed_dates.min().strftime("%Y-%m-%d") if not parsed_dates.isna().all() else "N/A"
    date_max = parsed_dates.max().strftime("%Y-%m-%d") if not parsed_dates.isna().all() else "N/A"
    expected_per_city = int(cfg["cleaning"]["expected_days_total"])

    city_coverage_lines = ["| City | `city_id` | Actual Days | Expected Days | Status |", "|---|---|---:|---:|---|"]
    for _, city in geo_top_df.iterrows():
        cid = str(city["geonameid"])
        cname = str(city["asciiname"])
        actual = int((aladhan_df["city_id"] == cid).sum())
        status = "Complete" if actual == expected_per_city else f"Mismatch ({actual - expected_per_city:+d})"
        city_coverage_lines.append(f"| {cname} | `{cid}` | {actual} | {expected_per_city} | {status} |")
    city_coverage_md = "\n".join(city_coverage_lines)

    # Raw defect examples
    sample_fajr = str(aladhan_df["Fajr"].iloc[0])
    eest_rows = aladhan_df[aladhan_df["Fajr"].astype(str).str.contains(r"\(EEST\)", regex=True, na=False)]
    sample_eest = str(eest_rows["Fajr"].iloc[0]) if not eest_rows.empty else "None observed"
    sample_alt = str(geo_top_df["alternatenames"].iloc[0])[:100] + "..."

    # 3. Wikipedia
    fixed_df, movable_df = _parse_wikipedia_tables(cfg)
    wiki_df = pd.concat([fixed_df, movable_df], ignore_index=True)
    footnote_rows = int(
        wiki_df["English name"].astype(str).str.contains(r"\[[^\]]+\]", regex=True).sum()
    )

    logger.info(
        "Profiled AlAdhan (%d rows, %d duplicates) and Wikipedia (%d fixed + %d movable = %d rows).",
        len(aladhan_df),
        dup_count,
        len(fixed_df),
        len(movable_df),
        len(wiki_df),
    )

    report_path = root / cfg["paths"]["reports_dir"] / "data_quality_report.md"
    report_content = f"""# Data Quality & Profiling Report (Stage 2)

Generated 100% offline from SHA-256 verified cached files in `data/raw/`.

## 1. Source Inventory & Dimensions

| Source | Scope | Raw Rows | Columns |
|---|---|---:|---:|
| **GeoNames Egypt (`geonames_EG.txt`)** | Full country dump (`EG.txt`); {len(geo_top_df)} top populated cities (`feature_class == 'P'`) selected, {geo_scope_excluded:,} valid records scope-excluded | {geo_total_rows:,} | {len(geo_top_df.columns)} |
| **AlAdhan Prayer & Hijri Calendar** | 180 monthly JSONs (5 cities × 36 months) | {len(aladhan_df):,} | {len(aladhan_df.columns)} |
| **Wikipedia: Public holidays in Egypt** | Fixed table ({len(fixed_df)} rows) + Movable table ({len(movable_df)} rows) | {len(wiki_df)} | {len(wiki_df.columns)} |

---

## 2. GeoNames Source Reconciliation & Top-5 Cities Profiling

- **Total Raw GeoNames Records (`EG.txt`)**: {geo_total_rows:,}
- **Selected Top-{len(geo_top_df)} Cities (`feature_class == 'P'`)**: {len(geo_top_df)}
- **Intentional Scope Exclusions** (`data/interim/geonames_scope_excluded.csv`): {geo_scope_excluded:,} valid out-of-scope records
  - Non-populated feature classes (`feature_class != 'P'`): {geo_non_pop:,}
  - Duplicate `asciiname` among populated places (lower population): {geo_dup_pop_names:,}
  - Populated places outside top {len(geo_top_df)} by population: {geo_outside_top_n:,}

Selected top {len(geo_top_df)} populated places (`feature_class == 'P'`) by population:

| `geonameid` | `asciiname` | `population` | `latitude` | `longitude` | `timezone` |
|---|---|---:|---:|---:|---|
""" + "\n".join(
        f"| `{r['geonameid']}` | {r['asciiname']} | {int(r['population']):,} | {r['latitude']} | {r['longitude']} | `{r['timezone']}` |"
        for _, r in geo_top_df.iterrows()
    ) + f"""

### GeoNames Missing Values (Top {len(geo_top_df)} Selected Cities)
{_missing_summary_md(geo_top_df)}

---

## 3. AlAdhan Calendar Profiling

- **Date Range Coverage**: `{date_min}` to `{date_max}`
- **Duplicate `(city_id, gregorian_date_raw)` Rows**: **{dup_count}**
- **Expected vs. Actual Days per City**: {expected_per_city:,} expected days (2023: 365, 2024: 366 leap year, 2025: 365)

{city_coverage_md}

### AlAdhan Missing Values
{_missing_summary_md(aladhan_df)}

---

## 4. Wikipedia Holidays Profiling

- **Fixed-Date Holidays Table**: {len(fixed_df)} rows
- **Movable Holidays Table**: {len(movable_df)} rows
- **Rows with Footnote Markers (`[...]`) in `English name`**: {footnote_rows}

### Wikipedia Missing Values (Combined Tables)
{_missing_summary_md(wiki_df)}

---

## 5. Observed Raw Data Defects

1. **Bracketed Timezone Suffixes in AlAdhan Prayer Times**:
   - All prayer time strings carry `(EET)` or `(EEST)` suffixes (e.g., `{sample_fajr}`, `{sample_eest}`), preventing direct time parsing without regex stripping and timezone label extraction.
2. **Packed Multilingual `alternatenames` in GeoNames**:
   - Arabic city names are embedded inside comma-separated multilingual strings alongside Latin/Cyrillic variants (e.g., `{sample_alt}`).
3. **Wikipedia Structural & Textual Defects**:
   - Holidays are split across two HTML tables: fixed Gregorian dates (7 rows) vs. movable lunar/Coptic dates (5 rows).
   - Footnote markers such as `[1]`, `[2]`, `[3]`, `[4]` appear inside holiday names and descriptions.
   - Multi-day Islamic holidays appear as ranges (`1–3 Shawwal`, `10–13 Zul-Higga`) and `Sham El Nessim` lists `April or May` rather than a fixed date.
   - `Labour Day` has a missing (`NaN`) `Description`.

---

## 6. Missing-Value & Rejection Policy

- **No Silent Drops**: Every raw record must be accounted for (`raw_rows == selected_rows + scope_excluded_rows + rejected_rows` for GeoNames; `raw_rows == clean_rows + rejected_rows` for AlAdhan and expanded Wikipedia records).
- **Scope Exclusions vs. Data-Quality Rejections**: Valid out-of-scope GeoNames records (non-`P` feature classes, lower-population duplicate `asciiname`s, and places outside the top 5 by population) are routed to `data/interim/geonames_scope_excluded.csv` with an explicit `exclusion_reason`, rather than being classified as data-quality failures.
- **Rejection Routing**: Any invalid GeoNames records, duplicate `(city_id, gregorian_date)` AlAdhan rows, invalid dates, or unparseable/out-of-window holiday records are routed to `data/rejected/geonames_rejected.csv`, `data/rejected/aladhan_rejected.csv`, or `data/rejected/holidays_rejected.csv` with an explicit `reject_reason` column.
- **Missing Non-Key Text**: Optional descriptive fields (e.g., Wikipedia `Description` for `Labour Day`) are retained and imputed/flagged rather than dropped.
"""
    report_path.write_text(report_content, encoding="utf-8")
    logger.info("Generated %s", report_path.relative_to(root))


if __name__ == "__main__":
    run_profiling()
