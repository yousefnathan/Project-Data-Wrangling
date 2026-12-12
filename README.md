# Project 25 — Egypt Calendar, Public Holidays & Prayer Times (2023–2025)

## 1. Question
How do daily Islamic prayer times, daylight duration, Ramadan timing, and national/religious public holidays align across Egypt's 5 largest cities from 2023 to 2025 once standardized to UTC across Egypt's resumed Daylight Saving Time (DST) transitions?  
This pipeline produces a reproducible, validated, and analysis-ready daily calendar (`daily_calendar.csv`) and long-format prayer schedule (`prayer_times_long.csv`) from three heterogeneous raw sources.

---

## 2. Sources
All three sources are evaluated in detail in [`reports/source_evaluation.md`](reports/source_evaluation.md):

| Source | Contents | Main Raw Defects |
|---|---|---|
| **GeoNames Egypt (`EG.txt`)** | Geographic gazetteer of Egyptian places (`35,030` rows, `19` columns, no header row). | No header row; Arabic city names packed inside comma-separated multilingual `alternatenames` strings alongside non-Arabic tokens. |
| **AlAdhan Prayer Times & Hijri API (`/v1/calendar`)** | 180 monthly JSON files (5 cities × 36 months, `2023–2025`) with Gregorian/Hijri dates and 6 daily prayer times (`method=5`). | Prayer time strings include bracketed timezone suffixes (`(EET)` / `(EEST)`); Gregorian dates formatted `DD-MM-YYYY`; tabular Hijri dates can differ by ±1 day from moon sighting. |
| **Wikipedia: Public holidays in Egypt** | HTML page with 2 `wikitable` tables: 7 fixed-date holidays and 5 movable religious/Coptic holidays. | Footnote markers (`[1]`–`[4]`) embedded in names; multi-day Hijri ranges (`1–3 Shawwal`, `10–13 Zul-Higga`); `Sham El Nessim` listed as `April or May`; `Labour Day` missing description. |

---

## 3. How to Run
1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
2. **One-command offline run (default)**:
   Verifies all 183 SHA-256 hashes in `data/raw/MANIFEST.csv` (including `geonames_EG.zip`, `geonames_EG.txt`, 180 AlAdhan JSONs, and `wikipedia_holidays.html`) and runs Stages 2–7 (`profiling → cleaning → transformation → integration → validation → visualization`) using cached raw files with zero network access:
   ```bash
   python -m src.pipeline
   ```
3. **Cache-preserving fetch + full pipeline**:
   Runs Stage 1 using existing local caches (downloading only missing raw files and preserving original `retrieved_at_utc` timestamps for cached files) before running Stages 2–7:
   ```bash
   python -m src.pipeline --fetch
   ```
4. **Forced refresh + full pipeline**:
   Forces Stage 1 re-download of raw sources (requiring a real team contact email via `TEAM25_CONTACT_EMAIL` or `config.yaml` `http.contact_email` and failing closed if `robots.txt` disallows or cannot be fetched/parsed/validated) and updates `retrieved_at_utc` only for successfully downloaded files:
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

---

## 4. Row Counts & Reconciliation
Every raw record is accounted for with zero silent drops:

| Source | Raw Rows | Clean / Selected | Scope Excluded | Rejected Rows | Final Output (`data/final/`) |
|---|---:|---:|---:|---:|---|
| **GeoNames** | 35,030 (`EG.txt`) | 5 (`cities_clean.csv`) | 35,025 (`geonames_scope_excluded.csv`) | 0 (`geonames_rejected.csv`) | Merged into `daily_calendar.csv` |
| **AlAdhan** | 5,480 (180 JSONs) | 5,480 | — | 0 (`aladhan_rejected.csv`) | `daily_calendar.csv` (**5,480** rows × 42 cols) & `prayer_times_long.csv` (**32,880** rows × 21 cols) |
| **Wikipedia** | 12 source-table rows (7 fixed + 5 movable) | 51 expanded holiday-days (50 unique dates) | — | 0 (`holidays_rejected.csv`) | `holiday_matching_report.csv` (**51** rows × 7 cols); **250** holiday city-days in `daily_calendar.csv` |

---

## 5. Key Cleaning Decisions
1. **Dynamic Top-5 City Selection**: Selected the top 5 populated places (`feature_class == 'P'`) by population directly from GeoNames (`Cairo`, `Alexandria`, `Giza`, `Shubra al Khaymah`, `Port Said`) rather than hardcoding fragile transliterations.
2. **Unicode Arabic Name Extraction**: Split `alternatenames` on commas and matched standard Arabic tokens (`^[\u0621-\u064A][\u0621-\u064A\s\-]+$`), avoiding single-character non-Arabic-script artifacts (e.g., `ە` in Alexandria's list).
3. **Timezone Suffix Extraction & Regex Stripping**: Extracted `(EET)` / `(EEST)` into `raw_tz_label` and stripped `\s*\([^)]*\)` from all 6 prayer columns so times parse cleanly.
4. **Exact `Africa/Cairo` → `UTC` DST Conversion**: Used `zoneinfo.ZoneInfo("Africa/Cairo")` to convert local prayer times to UTC across all 6 Egypt DST transitions in 2023–2025 (`+02:00` ↔ `+03:00`).
5. **Offline Movable Holiday Resolution**: Resolved Islamic holidays (`1 Muharram`, `12 Rabi' al-Awwal`, `1–3 Shawwal`, `10–13 Zul-Higga`) against the cached AlAdhan Hijri-to-Gregorian mapping and computed `Sham El Nessim` (Monday after Orthodox Easter) offline via Meeus's Julian Easter algorithm.
6. **Holiday Date Aggregation Before Merge**: Aggregated `holidays_clean.csv` by `holiday_date` (joining overlapping names like `2023-06-30`: `30 June Day; Eid al-Adha (Day 3)` with `"; "`) so the `many_to_one` merge preserves exactly 5,480 calendar rows.
7. **Zero-Drop Reconciliation & Validation Gates**: Built explicit scope-exclusion auditing (`data/interim/geonames_scope_excluded.csv`), rejection routing (`data/rejected/geonames_rejected.csv`, `data/rejected/aladhan_rejected.csv`, `data/rejected/holidays_rejected.csv`), and 11 automated validation gates in `src/validation.py` (`11/11 PASS`).

---

## 6. Figures
All 6 figures are generated with `pandas.DataFrame.plot()` in `reports/figures/` (see [`reports/visualization_notes.md`](reports/visualization_notes.md)):

1. **`fig1_cairo_sunrise_sunset_utc.png`**: In UTC, Cairo's 2024 sunrise reaches `02:53 UTC` on `2024-06-06` and sunset peaks at `17:00 UTC` on `2024-06-22`, showing smooth seasonal curves without DST jumps.
2. **`fig2_holidays_per_year.png`**: Each year (2023–2025) contains 7 fixed national holiday-days and 10 movable religious/Coptic holiday-days (17 per year, 51 total).
3. **`fig3_ramadan_day_length.png`**: Mean Ramadan daylight decreases from `12.63` hours in 2023 to `12.30` hours in 2024 and `11.97` hours in 2025 as the lunar month shifts earlier into winter/spring.
4. **`fig4_missing_values_before_after.png`**: All 11 core calendar and prayer columns show `0.00%` missing values in both the raw AlAdhan cache and the final published daily calendar.
5. **`fig5_day_length_distribution.png`**: Across all 5,480 city-days, `day_length_minutes` spans `607.0` to `851.0` minutes (median `731.0` min), within realistic bounds for Egypt's latitudes.
6. **`fig6_merge_match_counts.png`**: In the `Holidays → Calendar` merge, `250` city-days match holidays (`both`), `5,230` are non-holiday days (`left_only`), and `0` holidays are unmatched (`right_only`).

---

## 7. Verified Capabilities vs. Limitations
### Verified Functionality
- **Offline Reproducibility**: `python -m src.pipeline` verifies all 183 SHA-256 hashes in `data/raw/MANIFEST.csv` and completes Stages 2–7 offline.
- **Automated Validation**: 11/11 validation gates in `src/validation.py` pass (`geonames_source_reconciliation`: `35,030 == 5 + 35,025 + 0`; `raw_to_final_reconciliation`: `5,480 == 5,480 + 0`).
- **Fail-Closed Scraping**: `fetch_wikipedia_holidays` aborts if `robots.txt` disallows or cannot be fetched/parsed, and requires a real team contact email before live scraping.

### Limitations
- **Tabular Hijri vs. Moon Sighting**: AlAdhan uses the `HJCoSA` tabular Hijri calculation, so resolved Islamic holiday dates (`Eid al-Fitr`, `Eid al-Adha`, `Islamic New Year`, `Prophet Muhammad's Birthday`) may differ by ±1 day from Egypt's official moon-sighting announcements. No authoritative official moon-sighting dataset is integrated in this pipeline to measure actual discrepancies.
- **Wikipedia HTML Structure**: Scraping relies on `wikitable` ordering and text patterns on Wikipedia's *Public holidays in Egypt* page; future page edits could require parser updates.
- **Geographic Scope**: Analysis covers Egypt's top 5 most populous cities (`Cairo`, `Alexandria`, `Giza`, `Shubra al Khaymah`, `Port Said`); smaller governorates (e.g., Aswan, Luxor) are outside the current `top_n_cities: 5` scope.
- **Live Scraping Contact Email**: `config.yaml` intentionally leaves `http.contact_email` blank so no placeholder `example.edu` address is used; a real team contact email must be configured before running `--refresh` or uncached `--fetch`.

---

## 8. Team Roles

| Team Member | Role | Owned Files |
|---|---|---|
| **Member 1** | Ingestion & Provenance Lead | `config.yaml`, `src/utils.py`, `src/ingestion.py`, `data/raw/MANIFEST.csv`, `reports/source_evaluation.md`, `schedule.md` |
| **Member 2** | Profiling & GeoNames Cleaning Lead | `src/profiling.py`, `reports/data_quality_report.md`, `src/cleaning.py` (GeoNames & AlAdhan), `data/interim/geonames_scope_excluded.csv`, `data/rejected/`, `reports/cleaning_changelog.csv` |
| **Member 3** | Holiday Resolution & Testing Lead | `src/cleaning.py` (Wikipedia & holiday expansion), `reports/fuzzy_match_review.csv`, `tests/` |
| **Member 4** | Timezone/DST & Reshaping Lead | `src/transformation.py`, `data/interim/calendar_transformed.csv`, `data/interim/prayer_times_long.csv` |
| **Member 5** | Integration & Validation Lead | `src/integration.py`, `src/validation.py`, `reports/integration_report.md`, `reports/validation_report.md`, `data/final/*.csv` |
| **Member 6** | Visualization & Orchestration Lead | `src/visualization.py`, `src/pipeline.py`, `reports/figures/`, `reports/visualization_notes.md`, `README.md` |
