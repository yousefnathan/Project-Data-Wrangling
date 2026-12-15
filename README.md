<div align="center">

# Project 25 — Egypt Calendar, Public Holidays & Prayer Times (2023–2025)

**Reproducible multi-source data wrangling pipeline aligning UTC-standardized prayer times, daylight duration, Ramadan timing, and public holidays across Egypt's 5 largest cities.**

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![pandas](https://img.shields.io/badge/pandas-2.2.3-150458?style=for-the-badge&logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![Topic](https://img.shields.io/badge/Domain-Data%20Wrangling-0E7C7B?style=for-the-badge)](#)
[![Region](https://img.shields.io/badge/Region-Egypt-C8102E?style=for-the-badge)](#)
[![Coverage](https://img.shields.io/badge/Coverage-2023%E2%80%932025-6F42C1?style=for-the-badge)](#)
[![Status](https://img.shields.io/badge/Status-Completed-2EA44F?style=for-the-badge)](#)

</div>

---

## ✨ Highlights

How do daily Islamic prayer times, daylight duration, Ramadan timing, and national/religious public holidays align across Egypt's 5 largest cities (`Cairo`, `Alexandria`, `Giza`, `Shubra al Khaymah`, and `Port Said`) from `2023` to `2025` once standardized to UTC across Egypt's resumed Daylight Saving Time (DST) transitions?

This pipeline ingests three heterogeneous raw sources, enforces zero-drop source-to-final reconciliation, converts all local `Africa/Cairo` prayer times across 6 DST transitions (`+02:00` ↔ `+03:00`) to UTC, and publishes validated wide and long analytical datasets.

| Metric | Verified Count | Details |
|---|---:|---|
| **GeoNames Raw Records** | `35,030` | `5` top cities selected (`cities_clean.csv`); `35,025` scope-excluded with explicit reasons |
| **Daily Calendar (`daily_calendar.csv`)** | `5,480` | `1,096` days (`2023–2025`) × `5` cities × `42` columns |
| **Long Prayer Schedule (`prayer_times_long.csv`)** | `32,880` | `5,480` city-days × `6` daily prayer events × `21` columns |
| **Cached AlAdhan API Files** | `180` | `5` cities × `36` monthly JSON files (`method=5`) |
| **Manifest Integrity (`MANIFEST.csv`)** | `183` | SHA-256 verified files (`geonames_EG.zip`, `geonames_EG.txt`, `180` JSONs, `wikipedia_holidays.html`) |
| **Public Holidays (`holiday_matching_report.csv`)** | `12` → `51` | `12` source holidays (`7` fixed + `5` movable) expanded to `51` holiday-days (`250` city-days) |
| **Automated Validation Gates** | `11 / 11` | `100%` pass rate (`0` failing rows) in `src/validation.py` |

---

## 🔄 Pipeline Architecture

```mermaid
flowchart LR
    classDef source fill:#EEF6FF,stroke:#2B6CB0,stroke-width:1.5px,color:#1A365D
    classDef stage fill:#F0FFF4,stroke:#2F855A,stroke-width:1.5px,color:#1C4532
    classDef output fill:#FAF5FF,stroke:#6B46C1,stroke-width:1.5px,color:#322659

    S1["GeoNames Egypt (EG.txt)<br/>35,030 rows"]:::source
    S2["AlAdhan API Cache<br/>180 monthly JSONs"]:::source
    S3["Wikipedia Holidays<br/>12 table rows"]:::source

    P1["1. Ingestion<br/>src/ingestion.py"]:::stage
    P2["2. Profiling<br/>src/profiling.py"]:::stage
    P3["3. Cleaning<br/>src/cleaning.py"]:::stage
    P4["4. Integration<br/>src/integration.py"]:::stage
    P5["5. Transformation<br/>src/transformation.py"]:::stage
    P6["6. Validation<br/>src/validation.py"]:::stage
    P7["7. Visualization<br/>src/visualization.py"]:::stage

    O1["daily_calendar.csv<br/>5,480 x 42"]:::output
    O2["prayer_times_long.csv<br/>32,880 x 21"]:::output
    O3["holiday_matching_report.csv<br/>51 x 7"]:::output
    O4["data_dictionary.csv<br/>70 columns"]:::output
    O5["reports/ & figures/<br/>7 reports + 6 PNGs"]:::output

    S1 --> P1
    S2 --> P1
    S3 --> P1
    P1 --> P2 --> P3 --> P4 --> P5 --> P6 --> P7
    P6 --> O1
    P6 --> O2
    P6 --> O3
    P6 --> O4
    P7 --> O5
```

> **Note on Orchestration**: [`src/pipeline.py`](src/pipeline.py) orchestrates all stages via `config.yaml`, verifying SHA-256 hashes in `data/raw/MANIFEST.csv` in default `--offline` mode before running `profiling → cleaning → transformation → integration → validation → visualization`.

---

## 📦 Data Sources

All three sources are evaluated in detail in [`reports/source_evaluation.md`](reports/source_evaluation.md).

| Source | Format | Extraction Method | Records |
|---|---|---|---|
| **GeoNames Egypt (`geonames_EG.txt`)** | ![TSV](https://img.shields.io/badge/TSV-No%20Header-4A5568?style=flat-square) | ![Local Dump](https://img.shields.io/badge/Local%20Gazetteer-ZIP%20Extract-2B6CB0?style=flat-square) | `35,030` rows (`19` cols) → `5` cities selected, `35,025` scope-excluded |
| **AlAdhan Prayer Times & Hijri API (`/v1/calendar`)** | ![JSON](https://img.shields.io/badge/JSON-180%20Files-D69E2E?style=flat-square) | ![REST API](https://img.shields.io/badge/REST%20API-Cached%20Monthly-2F855A?style=flat-square) | `5,480` daily records (`5` cities × `36` months, `2023–2025`, `method=5`) |
| **Wikipedia: Public holidays in Egypt** | ![HTML](https://img.shields.io/badge/HTML-2%20Wikitables-E53E3E?style=flat-square) | ![Web Scrape](https://img.shields.io/badge/BeautifulSoup-robots.txt%20Fail--Closed-6B46C1?style=flat-square) | `12` source rows (`7` fixed + `5` movable) → `51` expanded holiday-days |

---

## 📂 Deep-Dive Details

<details>
<summary><strong>1. Full Project Structure Tree</strong></summary>

```text
.
├── config.yaml                               # Pipeline scope, paths, HTTP retry/rate-limit, and DST settings
├── README.md                                 # Project documentation
├── requirements.txt                          # Pinned Python dependencies
├── schedule.md                               # Refresh cadence & cron / Windows Task Scheduler runbook
├── data/
│   ├── raw/
│   │   ├── MANIFEST.csv                      # 183-entry SHA-256 provenance manifest
│   │   ├── geonames_EG.zip                   # Raw GeoNames Egypt archive
│   │   ├── geonames_EG.txt                   # Extracted GeoNames gazetteer (35,030 rows)
│   │   ├── wikipedia_holidays.html           # Cached Wikipedia Egypt public holidays HTML
│   │   └── aladhan_cache/                    # 180 monthly JSON files (5 cities x 36 months)
│   ├── interim/
│   │   ├── cities_clean.csv                  # Top 5 Egyptian cities with Arabic names
│   │   ├── geonames_scope_excluded.csv       # 35,025 excluded GeoNames records with reason codes
│   │   ├── aladhan_clean.csv                 # 5,480 cleaned daily AlAdhan records
│   │   ├── holidays_clean.csv                # 51 expanded holiday-days (2023-2025)
│   │   ├── calendar_transformed.csv          # 5,480 UTC-standardized wide records (34 cols)
│   │   ├── prayer_times_long.csv             # 32,880 long-format prayer rows (19 cols)
│   │   ├── daily_calendar_integrated.csv     # Merged wide dataset prior to validation
│   │   ├── prayer_times_long_integrated.csv  # Merged long dataset prior to validation
│   │   └── holiday_matching_report.csv       # Pre-validation holiday merge audit
│   ├── rejected/
│   │   ├── geonames_rejected.csv             # Rejected GeoNames rows (0 rows)
│   │   ├── aladhan_rejected.csv              # Rejected AlAdhan rows (0 rows)
│   │   └── holidays_rejected.csv             # Rejected holiday rows (0 rows)
│   └── final/
│       ├── daily_calendar.csv                # Final wide calendar (5,480 rows x 42 cols)
│       ├── prayer_times_long.csv             # Final long schedule (32,880 rows x 21 cols)
│       ├── holiday_matching_report.csv       # Final holiday matching table (51 rows x 7 cols)
│       └── data_dictionary.csv               # Schema documentation for all 70 output columns
├── logs/
│   └── pipeline.log                          # UTC-stamped execution logs
├── reports/
│   ├── source_evaluation.md                  # Raw source schema & defect assessment
│   ├── data_quality_report.md                # Pre-cleaning profiling findings
│   ├── cleaning_changelog.csv                # Auditable log of cleaning rules applied
│   ├── fuzzy_match_review.csv                # Candidate holiday/city fuzzy match review
│   ├── integration_report.md                 # Merge diagnostics (before/after/left/right counts)
│   ├── validation_report.md                  # 11/11 automated validation gate results
│   ├── visualization_notes.md                # Insights for all 6 generated figures
│   └── figures/                              # 6 matplotlib/pandas PNG charts
├── src/
│   ├── __init__.py
│   ├── utils.py                              # Config loader, logger, SHA-256 manifest verification
│   ├── ingestion.py                          # Stage 1: GeoNames, AlAdhan API, fail-closed Wikipedia scrape
│   ├── profiling.py                          # Stage 2: Raw profiling & data_quality_report.md
│   ├── cleaning.py                           # Stage 3: Top-5 selection, Arabic extraction, holiday expansion
│   ├── transformation.py                     # Stage 4: Africa/Cairo -> UTC DST conversion & wide-to-long reshape
│   ├── integration.py                        # Stage 5: Cities & aggregated holidays many_to_one merges
│   ├── validation.py                         # Stage 6: 11 quality gates & final CSV publishing
│   ├── visualization.py                      # Stage 7: 6 figures via pandas.DataFrame.plot()
│   └── pipeline.py                           # CLI orchestrator (--offline, --fetch, --refresh, --stage)
└── tests/
    ├── test_pipeline_features.py             # DST transitions, regex stripping, holiday aggregation, fuzzy match
    └── test_reconciliation_and_provenance.py # Zero-drop reconciliation, robots.txt fail-closed, manifest checks
```

</details>

<details>
<summary><strong>2. Per-Stage Explanation</strong></summary>

| Stage | Module | Core Responsibilities |
|---|---|---|
| **1. Ingestion** | [`src/ingestion.py`](src/ingestion.py) | Downloads or verifies cached `geonames_EG.zip`/`EG.txt`, 180 monthly AlAdhan `/v1/calendar` JSONs, and Wikipedia holidays HTML; enforces `robots.txt` fail-closed validation and real contact email checks; maintains `data/raw/MANIFEST.csv`. |
| **2. Profiling** | [`src/profiling.py`](src/profiling.py) | Profiles raw schemas, missingness, timezone suffixes, date formats, and footnote artifacts; writes [`reports/data_quality_report.md`](reports/data_quality_report.md). |
| **3. Cleaning** | [`src/cleaning.py`](src/cleaning.py) | Selects top 5 populated places (`feature_class == 'P'`) dynamically; extracts Unicode Arabic names; strips `(EET)`/`(EEST)` suffixes into `raw_tz_label`; resolves Islamic holidays via AlAdhan Hijri mapping and `Sham El Nessim` via Meeus's Julian Easter algorithm; logs exclusions/rejections. |
| **4. Transformation** | [`src/transformation.py`](src/transformation.py) | Converts local prayer times to UTC using `zoneinfo.ZoneInfo("Africa/Cairo")` across all 6 DST transitions (`2023–2025`); computes `day_length_minutes` / `day_length_hours` and `is_ramadan`; reshapes wide rows into `32,880` long prayer events. |
| **5. Integration** | [`src/integration.py`](src/integration.py) | Aggregates overlapping holidays by `holiday_date` (`"; "`), merges `cities_clean.csv` and `holidays_clean.csv` into the calendar (`many_to_one`), and outputs [`reports/integration_report.md`](reports/integration_report.md). |
| **6. Validation** | [`src/validation.py`](src/validation.py) | Executes 11 automated checks (completeness, uniqueness, chronological prayer order, time bounds, long/wide ratio, daylight bounds, Ramadan flag, and zero-drop reconciliation); publishes `data/final/*.csv` and [`reports/validation_report.md`](reports/validation_report.md). |
| **7. Visualization** | [`src/visualization.py`](src/visualization.py) | Generates 6 analytical figures in `reports/figures/` using `pandas.DataFrame.plot()` and writes [`reports/visualization_notes.md`](reports/visualization_notes.md). |

</details>

<details>
<summary><strong>3. Data Dictionary Summary (70 Documented Columns)</strong></summary>

The full column-level schema is published in [`data/final/data_dictionary.csv`](data/final/data_dictionary.csv).

| Output Table | Rows | Columns | Primary Key / Grain | Key Fields |
|---|---:|---:|---|---|
| **`daily_calendar.csv`** | `5,480` | `42` | `(city_id, gregorian_date)` | `city_id`, `city_name`, `arabic_name`, `latitude`, `longitude`, `population`, `timezone`, `gregorian_date`, `hijri_date`, `hijri_day`, `hijri_month`, `hijri_month_name`, `hijri_year`, `raw_tz_label`, local & UTC prayer times (`Fajr`..`Isha`, `*_utc`, `*_utc_hhmm`), `weekday`, `year`, `month`, `day`, `is_ramadan`, `day_length_minutes`, `day_length_hours`, `holiday_name`, `holiday_type`, `is_holiday` |
| **`prayer_times_long.csv`** | `32,880` | `21` | `(city_id, gregorian_date, prayer_name)` | `city_id`, `city_name`, `gregorian_date`, `year`, `month`, `day`, `weekday`, `hijri_date`, `hijri_day`, `hijri_month`, `hijri_month_name`, `hijri_year`, `is_ramadan`, `raw_tz_label`, `prayer_name`, `prayer_order` (`1–6`), `local_time`, `utc_datetime`, `utc_time`, `holiday_name`, `is_holiday` |
| **`holiday_matching_report.csv`** | `51` | `7` | `(holiday_date, holiday_name)` | `holiday_date`, `holiday_name`, `arabic_name`, `holiday_type` (`fixed`, `movable_hijri`, `movable_coptic`), `hijri_rule`, `matched_city_days`, `matched_calendar` |

</details>

<details>
<summary><strong>4. Validation & Reconciliation Results (11 / 11 PASS)</strong></summary>

From [`reports/validation_report.md`](reports/validation_report.md):

| # | Check Name | Status | Failing Rows | Verified Result |
|---:|---|---|---:|---|
| 1 | `five_cities_present` | **PASS** | `0` | Found `5` unique `city_id` values (expected `5`). |
| 2 | `complete_daily_coverage` | **PASS** | `0` | Missing city-days across `2023–2025`: `0` (`1,096` days/city). |
| 3 | `no_duplicate_city_days` | **PASS** | `0` | Duplicate `(city_id, gregorian_date)` rows: `0`. |
| 4 | `prayer_chronological_order` | **PASS** | `0` | Rows violating `Fajr < Sunrise < Dhuhr < Asr < Maghrib < Isha` (UTC): `0`. |
| 5 | `valid_time_bounds` | **PASS** | `0` | Out-of-bounds `HH:MM` values across `12` local/UTC columns: `0`. |
| 6 | `no_null_primary_keys` | **PASS** | `0` | Null primary key cells: `0` (wide) + `0` (long) = `0`. |
| 7 | `long_wide_row_ratio` | **PASS** | `0` | Long rows (`32,880`) == `6 ×` wide rows (`32,880`). |
| 8 | `day_length_realistic_bounds` | **PASS** | `0` | Rows outside `[540, 900]` minutes: `0` (`min=607.00`, `max=851.00`). |
| 9 | `ramadan_flag_consistency` | **PASS** | `0` | Rows where `is_ramadan != (hijri_month == 9)`: `0`. |
| 10 | `raw_to_final_reconciliation` | **PASS** | `0` | Raw AlAdhan (`5,480`) == final (`5,480`) + rejected (`0`). |
| 11 | `geonames_source_reconciliation` | **PASS** | `0` | Raw GeoNames (`35,030`) == selected (`5`) + scope-excluded (`35,025`) + rejected (`0`). |

</details>

---

## 📊 Visualizations

All 6 figures are generated with `pandas.DataFrame.plot()` in `reports/figures/` (see [`reports/visualization_notes.md`](reports/visualization_notes.md)).

| Figure | Insight |
|---|---|
| ![Cairo Sunrise and Sunset UTC](reports/figures/fig1_cairo_sunrise_sunset_utc.png) | **Fig 1 — Cairo Sunrise & Sunset (UTC, 2024)**: Sunrise reaches `02:53 UTC` on `2024-06-06` and sunset peaks at `17:00 UTC` on `2024-06-22`, showing smooth seasonal curves with zero DST jumps. |
| ![Public Holidays per Year](reports/figures/fig2_holidays_per_year.png) | **Fig 2 — Holidays per Year (2023–2025)**: Each year contains `7` fixed national holiday-days and `10` movable religious/Coptic holiday-days (`17` per year, `51` total). |
| ![Mean Ramadan Daylight Duration](reports/figures/fig3_ramadan_day_length.png) | **Fig 3 — Mean Ramadan Day Length**: Mean Ramadan daylight decreases from `12.63` hours (2023) to `12.30` hours (2024) and `11.97` hours (2025) as the lunar month shifts earlier into winter/spring. |
| ![Missing Values Before vs After](reports/figures/fig4_missing_values_before_after.png) | **Fig 4 — Missing Values Before vs. After**: All `11` core calendar and prayer columns show `0.00%` missing values in both the raw AlAdhan cache and the final published daily calendar. |
| ![Day Length Distribution](reports/figures/fig5_day_length_distribution.png) | **Fig 5 — Day Length Distribution**: Across all `5,480` city-days, `day_length_minutes` spans `607.0` to `851.0` minutes (median `731.0` min), within realistic bounds for Egypt's latitudes. |
| ![Merge Match Counts](reports/figures/fig6_merge_match_counts.png) | **Fig 6 — Holidays → Calendar Merge Counts**: `250` city-days match holidays (`both`), `5,230` are non-holiday days (`left_only`), and `0` holidays are unmatched (`right_only`). |

---

## 🚀 How to Run

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **One-command offline run (default)**:
   Verifies all `183` SHA-256 hashes in `data/raw/MANIFEST.csv` and runs Stages 2–7 (`profiling → cleaning → transformation → integration → validation → visualization`) with zero network access:
   ```bash
   python -m src.pipeline
   ```

3. **Cache-preserving fetch + full pipeline**:
   Runs Stage 1 using existing local caches (downloading only missing raw files and preserving original `retrieved_at_utc` timestamps for cached files) before running Stages 2–7:
   ```bash
   python -m src.pipeline --fetch
   ```

4. **Forced refresh + full pipeline**:
   Forces Stage 1 re-download of raw sources (requiring a real team contact email via `TEAM25_CONTACT_EMAIL` or `config.yaml` `http.contact_email`, and failing closed if `robots.txt` disallows or cannot be fetched/parsed/validated):
   ```powershell
   # PowerShell (example; replace with your real team email)
   $env:TEAM25_CONTACT_EMAIL = "<real-team-email@domain>"
   python -m src.pipeline --refresh
   ```
   ```bash
   # Linux / macOS
   TEAM25_CONTACT_EMAIL="<real-team-email@domain>" python -m src.pipeline --refresh
   ```

5. **Re-run a single stage**:
   ```bash
   python -m src.pipeline --stage validation
   ```

6. **Run automated tests**:
   ```bash
   python -m pytest -v
   ```

---

## ⚠️ Verified Capabilities & Limitations

### Verified Capabilities
- **Offline Reproducibility**: `python -m src.pipeline` verifies all `183` SHA-256 hashes in `data/raw/MANIFEST.csv` and completes Stages 2–7 offline.
- **Automated Validation**: `11 / 11` validation gates in `src/validation.py` pass (`geonames_source_reconciliation`: `35,030 == 5 + 35,025 + 0`; `raw_to_final_reconciliation`: `5,480 == 5,480 + 0`).
- **Fail-Closed Scraping**: `fetch_wikipedia_holidays` aborts if `robots.txt` disallows or cannot be fetched/parsed, and requires a real team contact email before live scraping.

### Honest Limitations
- **Tabular Hijri vs. Moon Sighting**: AlAdhan uses the `HJCoSA` tabular Hijri calculation, so resolved Islamic holiday dates (`Eid al-Fitr`, `Eid al-Adha`, `Islamic New Year`, `Prophet Muhammad's Birthday`) may differ by ±1 day from Egypt's official moon-sighting announcements. No authoritative official moon-sighting dataset is integrated in this pipeline to measure actual discrepancies.
- **Wikipedia HTML Structure**: Scraping relies on `wikitable` ordering and text patterns on Wikipedia's *Public holidays in Egypt* page; future page edits could require parser updates.
- **Geographic Scope**: Analysis covers Egypt's top `5` most populous cities (`Cairo`, `Alexandria`, `Giza`, `Shubra al Khaymah`, `Port Said`); smaller governorates (e.g., Aswan, Luxor) are outside the current `top_n_cities: 5` scope.
- **Live Scraping Contact Email**: `config.yaml` intentionally leaves `http.contact_email` blank so no placeholder `example.edu` address is used; a real team contact email must be configured before running `--refresh` or uncached `--fetch`.

---

## 👥 Team

| Member | Full Name | Student ID | Role | Owned Files |
|---|---|---|---|---|
| **Member 1** | Youssef Tarek Nathan | `931230365` | ![Files and Profiling Lead](https://img.shields.io/badge/Files%20and%20Profiling%20Lead-2B6CB0?style=flat-square) | `src/profiling.py`, `src/ingestion.py`, `src/utils.py`, `config.yaml`, `data/raw/`, `data/interim/`, `reports/` |
| **Member 2** | Youhanna Younan Emile | `931230353` | ![API and Integration Lead](https://img.shields.io/badge/API%20and%20Integration%20Lead-2F855A?style=flat-square) | `src/ingestion.py`, `src/integration.py`, `src/utils.py`, `config.yaml`, `data/raw/aladhan_cache/`, `data/interim/`, `data/final/`, `reports/` |
| **Member 3** | Mario Sameh William Sadek | `931230228` | ![Scraping and Text Lead](https://img.shields.io/badge/Scraping%20and%20Text%20Lead-6B46C1?style=flat-square) | `src/ingestion.py`, `src/profiling.py`, `src/cleaning.py`, `data/raw/`, `data/interim/`, `data/rejected/`, `reports/` |
| **Member 4** | Sara Mohamed Shoukry | `931230132` | ![Cleaning Lead](https://img.shields.io/badge/Cleaning%20Lead-D69E2E?style=flat-square) | `src/cleaning.py`, `src/profiling.py`, `src/integration.py`, `data/interim/`, `data/rejected/`, `reports/` |
| **Member 5** | Roaa Mohamed Abdelhamid Ahmed | `931250626` | ![Dates and Transformation Lead](https://img.shields.io/badge/Dates%20and%20Transformation%20Lead-0E7C7B?style=flat-square) | `src/transformation.py`, `src/visualization.py`, `tests/test_pipeline_features.py`, `data/interim/`, `data/final/`, `reports/figures/` |
| **Member 6** | Safya Mohamed Abdelmonsef | `931250627` | ![Validation and Publishing Lead](https://img.shields.io/badge/Validation%20and%20Publishing%20Lead-C8102E?style=flat-square) | `src/validation.py`, `src/pipeline.py`, `src/utils.py`, `config.yaml`, `README.md`, `data/final/`, `logs/`, `reports/` |

> **Note:** Files shared between members were uploaded and updated by more than one member, following the role sequence and priority defined in the project plan, without conflict.
