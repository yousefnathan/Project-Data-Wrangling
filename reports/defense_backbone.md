# Project 25 — Audited Defense Backbone & Technical Reference

This document supersedes the outdated technical claims in `Project25StudyandDefenseBackbone.pdf` and aligns every defense answer, row-lineage example, and team-role allocation with the actual implementation and verified outputs.

---

## 1. Corrections Applied vs. Original Defense PDF

1. **Movable Holiday Resolution**:
   - *Previous claim*: Resolved via live `hToGCalendar` API calls.
   - *Actual implementation*: Resolved 100% offline in `src/cleaning.py` (`clean_wikipedia_holidays`) using the Hijri dates (`hijri_day`, `hijri_month`, `hijri_year`) embedded in the cached AlAdhan monthly `/v1/calendar` responses (`aladhan_clean.csv`). `Sham El Nessim` is computed deterministically via `_orthodox_easter_gregorian` (Meeus Julian algorithm + 1 day).
2. **Cairo Fajr Example (2024-01-15)**:
   - *Previous claim*: `"05:20 (EET)" -> 03:20 UTC`.
   - *Verified data*: `data/raw/aladhan_cache/cairo_2024_01.json` (entry `15-01-2024`) has `Fajr: "05:21 (EET)"`, which converts in `data/final/daily_calendar.csv` and `data/final/prayer_times_long.csv` to `03:21 UTC` (`2024-01-15T03:21:00Z`).
3. **GeoNames Source-Level Reconciliation**:
   - *Verified reconciliation*: `35,030` raw records in `data/raw/geonames_EG.txt` = `5` selected cities (`data/interim/cities_clean.csv`) + `35,025` intentional scope exclusions (`data/interim/geonames_scope_excluded.csv`, with explicit `exclusion_reason` values `non_populated_feature_class`, `duplicate_asciiname_lower_population`, and `outside_top_n_population`) + `0` invalid/rejected records (`data/rejected/geonames_rejected.csv`).
   - Enforced by automated gate #11 (`geonames_source_reconciliation`) in `src/validation.py` (`11/11` checks pass).
4. **Raw Provenance & Manifest**:
   - `data/raw/MANIFEST.csv` tracks all **183** raw artifacts (`geonames_EG.zip`, `geonames_EG.txt`, 180 AlAdhan JSONs, and `wikipedia_holidays.html`), preserves original `retrieved_at_utc` timestamps when cached files are reused, and records `12` source-table rows (`7` fixed + `5` movable) for Wikipedia.
5. **Wikipedia `robots.txt` Fail-Closed Policy**:
   - `fetch_wikipedia_holidays` in `src/ingestion.py` aborts scraping (without sending any target-page request) if `robots.txt` disallows the URL or cannot be retrieved/parsed, and requires a real team contact email in `config.yaml` (`http.contact_email`) or `TEAM25_CONTACT_EMAIL` before live scraping.
6. **Labour Day Missing Description**:
   - `reports/data_quality_report.md` accurately reports `Description` missingness as `1` (`8.33%` of 12 Wikipedia source-table rows), matching the defect note for `Labour Day`.
7. **Hijri Discrepancy Reporting Scope**:
   - AlAdhan uses the `HJCoSA` tabular Hijri calendar, which can differ by ±1 day from official Egyptian moon-sighting announcements. No authoritative official moon-sighting dataset is integrated in this pipeline, so no actual discrepancy comparison is claimed or logged.

---

## 2. Verified Functionality vs. Limitations

### Verified Functionality
- **Offline Execution**: `python -m src.pipeline` verifies all 183 SHA-256 hashes in `data/raw/MANIFEST.csv` and completes Stages 2–7 with zero network access.
- **Automated Validation**: `11/11` validation gates in `src/validation.py` pass (`reports/validation_report.md`).
- **Time Standardization**: All 6 Egypt DST transitions in 2023–2025 (`2023-04-28`, `2023-10-27`, `2024-04-26`, `2024-11-01`, `2025-04-25`, `2025-10-31`) are handled via `zoneinfo.ZoneInfo("Africa/Cairo")`.
- **Merge Cardinality**: Cities (`5,480` matched) and aggregated Holidays (`250` holiday city-days, `5,230` non-holiday, `0` unmatched `right_only`) merge `many_to_one` without row duplication.

### Limitations
- **Tabular Hijri vs. Moon Sighting**: Without an authoritative announced-date dataset, ±1 day differences between `HJCoSA` and official sightings remain a documented limitation rather than a measured metric.
- **Wikipedia HTML Coupling**: Parsing depends on `wikitable` structure on Wikipedia's *Public holidays in Egypt* page.
- **Top-5 City Scope**: Only the top 5 populated places in Egypt are included (`top_n_cities: 5`).
- **Live Scraping Contact Email**: `config.yaml` leaves `http.contact_email` blank so no placeholder `example.edu` address is used; a real team contact email must be provided before running `--refresh` or uncached `--fetch`.

---

## 3. Consistent Team Role Allocation (Aligned with `README.md`)

| Team Member | Role | Owned Files | Oral Defense Focus |
|---|---|---|---|
| **Member 1** | Ingestion & Provenance Lead | `config.yaml`, `src/utils.py`, `src/ingestion.py`, `data/raw/MANIFEST.csv`, `reports/source_evaluation.md`, `schedule.md` | Fail-closed `robots.txt`, `--offline`/`--fetch`/`--refresh`, SHA-256 manifest (183 entries), timestamp preservation |
| **Member 2** | Profiling & GeoNames Cleaning Lead | `src/profiling.py`, `reports/data_quality_report.md`, `src/cleaning.py` (GeoNames & AlAdhan), `data/interim/geonames_scope_excluded.csv`, `data/rejected/`, `reports/cleaning_changelog.csv` | `35,030 == 5 + 35,025 + 0` reconciliation, Arabic regex extraction, `Labour Day` missingness |
| **Member 3** | Holiday Resolution & Testing Lead | `src/cleaning.py` (Wikipedia & holiday expansion), `reports/fuzzy_match_review.csv`, `tests/` | Offline Hijri lookup from cached AlAdhan JSONs, Meeus Orthodox Easter, unit & acceptance tests |
| **Member 4** | Timezone/DST & Reshaping Lead | `src/transformation.py`, `data/interim/calendar_transformed.csv`, `data/interim/prayer_times_long.csv` | `05:21 (EET) -> 03:21 UTC` trace, 6 `Africa/Cairo` DST transitions, wide vs. long formats |
| **Member 5** | Integration & Validation Lead | `src/integration.py`, `src/validation.py`, `reports/integration_report.md`, `reports/validation_report.md`, `data/final/*.csv` | `2023-06-30` overlap aggregation, `m:1` merge cardinality, `11/11` validation gates |
| **Member 6** | Visualization & Orchestration Lead | `src/visualization.py`, `src/pipeline.py`, `reports/figures/`, `reports/visualization_notes.md`, `README.md` | 6 pandas figures, Ramadan day-length shift, single-command CLI orchestration |

---

## 4. Verified Row-Lineage Traces

- **Normal Day (`2024-01-15`, Cairo)**: Raw `data/raw/aladhan_cache/cairo_2024_01.json` (`Fajr`: `"05:21 (EET)"`) → stripped to `05:21` with `raw_tz_label="EET"` → localized to `Africa/Cairo` (`+02:00`) → `03:21 UTC` (`2024-01-15T03:21:00Z`) in `data/final/daily_calendar.csv` and `data/final/prayer_times_long.csv`.
- **DST Start Day (`2023-04-28`, Cairo)**: Local offset switches `+02:00 -> +03:00` (`(EEST)`), handled by `ZoneInfo("Africa/Cairo")` without discontinuities in UTC curves.
- **Overlapping Holiday (`2023-06-30`)**: `30 June Day` (fixed) and `Eid al-Adha (Day 3)` (movable Hijri) are aggregated with `"; "` into `"30 June Day; Eid al-Adha (Day 3)"` before the `many_to_one` merge, preserving `5,480` daily calendar rows.
