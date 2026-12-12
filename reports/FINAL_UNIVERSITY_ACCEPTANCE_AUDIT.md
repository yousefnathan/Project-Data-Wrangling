# Project 25 — Final University Acceptance Audit

**Audit Date (UTC):** 2026-12-15  
**Authoritative Assignment Source:** `D:\Youhanna\DW_Project_Complete\DW Description\Data_Wrangling_Project.pdf` (Pages 1–4; Project 25 on Page 4)  
**Project Workspace:** `D:\Youhanna\DW_Project_Complete\DW Implementation\Data Wrangling`  
**Audit Mode:** Strictly read-only (zero modifications to code, config, tests, raw/final data, or existing reports/figures; only this audit report created)

---

## 1. Executive Verdict

**Final Verdict: `2. TECHNICALLY ACCEPTED` — implementation is working, but manual submission evidence remains.**

- **Technical Implementation (`PASS`)**: `python -m pytest -v` passes `18/18` tests (`0` failed, `0` skipped); `python -m compileall -q src tests` exits `0`; `python -m src.pipeline --offline` and a clean fresh-copy execution outside `D:\Youhanna` both exit `0`, verifying `183/183` SHA-256 raw manifest hashes, `35,030 == 5 + 35,025 + 0` GeoNames 1-to-1 reconciliation, `11/11` validation gates, all 4 final CSVs, and all 6 `pandas` figures.
- **Assignment Gaps & Manual Submission Deficiencies (`FAIL` / `NOT VERIFIED`)**:
  1. **No Git repository / 6-member commit history (`FAIL`)**: `git status` fails (`fatal: not a git repository`), whereas `Data_Wrangling_Project.pdf` (p. 2) requires commits from all 6 members spread across the semester.
  2. **Official Hijri discrepancy comparison not implemented (`PARTIAL`)**: `Data_Wrangling_Project.pdf` (p. 4, Pipeline step 4) requests recording days where the calculated Hijri date differs from the announced holiday date; no authoritative announced-date dataset is integrated, so this comparison is documented as a limitation rather than executed.
  3. **Blank Cover Sheet & Unresolved 10 vs. 15 Mark Discrepancy (`NOT VERIFIED`)**: `DSC_412_Group-Project_Cover_Sheet_HNU_Winter_2026.pdf` lacks Project 25 selection, 6 Arabic names, 6 Student IDs, and attendance signatures; `Data_Wrangling_Project.pdf` (p. 2, 10 marks) conflicts with the Cover Sheet (15 marks).
  4. **Unverified Personal Twist (`NOT VERIFIED`)**: `config.yaml` sets `top_n_cities: 5` and `years: [2023, 2024, 2025]`, which matches the default Project 25 scope; no instructor-assigned twist document is present.

---

## 2. Official Assignment Requirements Checklist

| Requirement (Source: `Data_Wrangling_Project.pdf`) | Category | Status | Evidence / File |
|---|---|---|---|
| 3 heterogeneous public sources (GeoNames, AlAdhan, Wikipedia) | Technical | **PASS** | `config.yaml:23-60`, `src/ingestion.py` |
| Dated raw snapshots + `MANIFEST.csv` with SHA-256 hashes | Technical | **PARTIAL** | `data/raw/MANIFEST.csv` (183 entries; AlAdhan uses `YYYY_MM` filenames; GeoNames/Wikipedia use undated filenames) |
| Ethical scraper (`robots.txt`, `User-Agent` + email, ≥1s delay, cache) | Technical | **PASS** | `src/ingestion.py:33-58, 249-365`, `config.yaml:61-67` |
| GeoNames no-header schema + Arabic names + top-5 dynamic selection | Technical | **PASS** | `src/cleaning.py:36-46, 88-222` |
| Strip `(EET)`/`(EEST)`, `Africa/Cairo` → UTC across 2023–2025 DST | Technical | **PASS** | `src/cleaning.py:31, 260-264`, `src/transformation.py:17-76` |
| Record days where Hijri date differs from announced holiday | Technical | **PARTIAL** | Documented as limitation (`README.md:88`, `reports/source_evaluation.md`); no official announced-date source |
| Derived features (weekday, Hijri month/year, holiday, Ramadan, day length) | Technical | **PASS** | `src/transformation.py:112-125` |
| Wide daily calendar + long prayer-times table + holiday matching report | Technical | **PASS** | `data/final/daily_calendar.csv`, `prayer_times_long.csv`, `holiday_matching_report.csv` |
| ≥8 automated validation checks with pass/fail report | Technical | **PASS** | `src/validation.py:70-243` (11 checks), `reports/validation_report.md` |
| ≥6 `pandas` figures (3 common + 3 Project 25-specific) + notes | Technical | **PASS** | `src/visualization.py:22-242`, `reports/figures/fig1`–`fig6` |
| Common submission skeleton + `data_dictionary.csv` + UTC `pipeline.log` | Technical | **PASS** | All mandatory paths present; `logs/pipeline.log` uses `%Y-%m-%dT%H:%M:%SZ` |
| 8-section `README.md` (2–3 pages) + `schedule.md` | Documentation | **PASS** | `README.md:1-110`, `schedule.md:1-31` |
| Fresh-copy offline execution + single-stage CLI rerun | Technical | **PASS** | Verified in temp directory (`exit 0`) |
| 6-member Git commit history | Manual / Team | **FAIL** | No `.git` repository (`git status` fails) |
| Personal twist evidence | Manual / Instructor | **NOT VERIFIED** | No instructor parameter record in workspace |
| Completed Cover Sheet + 10 vs. 15 mark clarification | Manual / Team & Instructor | **NOT VERIFIED** | Blank `DSC_412_Group-Project_Cover_Sheet_HNU_Winter_2026.pdf` |

---

## 3. Source Acquisition and Provenance

- **GeoNames (`PASS`)**: `config.yaml:24-48` configures `https://download.geonames.org/export/dump/EG.zip` and the 19-column `readme.txt` schema. `src/ingestion.py:120-152` (`fetch_geonames`) downloads `EG.zip`, extracts `EG.txt`, and `select_top_cities` (`src/ingestion.py:155-183`) dynamically filters `feature_class == 'P'`, sorts by `population` descending, and deduplicates `asciiname` to select `Cairo`, `Alexandria`, `Giza`, `Shubra al Khaymah`, and `Port Said` (not hardcoded).
- **AlAdhan (`PASS`)**: `config.yaml:50-54` configures `https://api.aladhan.com/v1/calendar/{year}/{month}` with `method: 5`. `fetch_aladhan_calendar` (`src/ingestion.py:186-246`) iterates 5 cities × 3 years × 12 months = `180` monthly requests, using `_request_with_retries` (`src/ingestion.py:83-117`: `timeout=20s`, `max_retries=3`, exponential backoff `2.0s * 2^(attempt-1)`, `request_delay=1.1s`), caching each JSON locally.
- **Wikipedia (`PASS`)**: `config.yaml:56-59` configures `https://en.wikipedia.org/wiki/Public_holidays_in_Egypt` and `robots_url`. `fetch_wikipedia_holidays` (`src/ingestion.py:327-365`) enforces `_resolve_user_agent` (`src/ingestion.py:33-58`, rejecting empty or `example.*` emails) and `_validate_and_parse_robots` (`src/ingestion.py:263-305`, failing closed on HTTP ≥400, HTML `Content-Type` or body, empty/malformed/garbage text, or missing `User-agent`) before `rp.can_fetch()`, never requesting the target page on any failure. Offline cache reuse skips all HTTP calls.
- **Source Evaluation (`PASS`)**: `reports/source_evaluation.md` (generated by `write_source_evaluation`, `src/ingestion.py:310-323`) documents Format, Reliability, Readability, Cleanliness, Longevity, and Known Defects & Mitigations for all 3 sources. *(Note: suitability is conveyed through the mitigation/usage framing rather than a separate column.)*

---

## 4. Raw Data Integrity

- **Manifest Completeness & Hashes (`PASS`)**: Independently verified `data/raw/MANIFEST.csv` (`183` rows):
  - `1` GeoNames ZIP (`data/raw/geonames_EG.zip`, `rows=0`, `retrieved_at_utc=2026-12-07T22:37:25Z`)
  - `1` GeoNames TXT (`data/raw/geonames_EG.txt`, `rows=35030`, `retrieved_at_utc=2026-12-07T22:40:33Z`)
  - `180` AlAdhan JSONs (`data/raw/aladhan_cache/*.json`, `rows=28–31` days each)
  - `1` Wikipedia HTML (`data/raw/wikipedia_holidays.html`, `rows=12` source-table records, `retrieved_at_utc=2026-12-07T22:44:16Z`)
  - `0` missing files, `0` unlisted raw files, `0` duplicate entries, `0` SHA-256 mismatches (`183/183` verified).
- **Timestamp Preservation (`PASS`)**: Verified via `_load_existing_manifest` / `_preserved_timestamp` (`src/ingestion.py:61-80`) and `test_cached_ingestion_preserves_timestamps_and_hash_failure_detected` (`tests/test_reconciliation_and_provenance.py:266-399`).
- **Dated Snapshot Naming (`PARTIAL`)**: `Data_Wrangling_Project.pdf` (p. 1) notes `(dated filenames)` under `data/raw/`. AlAdhan files include `{year}_{month:02d}` (`cairo_2024_01.json`), whereas `geonames_EG.zip`, `geonames_EG.txt`, and `wikipedia_holidays.html` use undated filenames and record retrieval dates in `MANIFEST.csv` (`retrieved_at_utc`).

---

## 5. Profiling and Cleaning

- **Profiling (`PASS`)**: `src/profiling.py:148-295` generates `reports/data_quality_report.md` offline after `verify_manifest`. Verified that `_missing_summary_md` (`src/profiling.py:137-145`) accurately reports `Description` missingness in Wikipedia as `1` (`8.33%`) for `Labour Day`, matching Section 5 defect #3.
- **Cleaning & Changelog (`PASS`)**: `src/cleaning.py` implements:
  - Arabic extraction (`_extract_arabic_name`, lines `36-46`)
  - Timezone suffix stripping (`TZ_BRACKET_RE`, line `31`; `clean_aladhan`, lines `225-351`)
  - Footnote stripping (`_clean_text`, lines `354-359`)
  - Fuzzy matching (`difflib.SequenceMatcher` at `fuzzy_match_threshold: 0.85`, `generate_fuzzy_match_review`, lines `388-470`) into `reports/fuzzy_match_review.csv` (`10` pairs)
  - Structured changelog (`reports/cleaning_changelog.csv`, `7` entries with `step, source, column, rule, rows_affected, before_example, after_example`)
  - Rejection routing (`data/rejected/geonames_rejected.csv`, `aladhan_rejected.csv`, `holidays_rejected.csv` — all `0` rows).
- **Source Accounting (`PASS`)**:
  - GeoNames: `35,030 = 5 + 35,025 + 0`
  - AlAdhan: `5,480 = 5,480 + 0`
  - Wikipedia: `12` source-table rows (`7` fixed + `5` movable) expanded across 2023–2025 into `51` holiday-days (`50` unique dates) + `0` rejected.
- **Official Hijri Discrepancy Requirement (`PARTIAL`)**: `Data_Wrangling_Project.pdf` (p. 4, step 4) states *"record days where the Hijri date differs from the announced holiday."* The implementation uses AlAdhan's `HJCoSA` tabular Hijri dates and logs a warning (`src/cleaning.py:625`), but **does not** compare against an authoritative announced-holiday dataset because no such dataset is in the pipeline (`README.md:88`).

---

## 6. GeoNames Reconciliation

**Status: `PASS`** (`src/cleaning.py:88-222`, `src/validation.py:70-88`)

Independently verified using `geonameid` across `data/raw/geonames_EG.txt` (`35,030` rows):
- Selected (`data/interim/cities_clean.csv`): **5** (`360630` Cairo, `361058` Alexandria, `360995` Giza, `349076` Shubra al Khaymah, `358619` Port Said)
- Scope-excluded (`data/interim/geonames_scope_excluded.csv`): **35,025** (`non_populated_feature_class`: `22,943`; `outside_top_n_population`: `10,413`; `duplicate_asciiname_lower_population`: `1,669`)
- Rejected (`data/rejected/geonames_rejected.csv`): **0**
- Pairwise overlaps: **0**; Missing IDs: **0**; Extra IDs: **0**. `35,030 == 5 + 35,025 + 0` holds at exact record-ID level.

---

## 7. Date and Time-Zone Processing

**Status: `PASS`** (`src/transformation.py:17-105`)

- **Date Coverage**: `2023-01-01` to `2025-12-31` (`2023`: 365, `2024`: 366, `2025`: 365 = `1,096` dates × `5` cities = `5,480` rows).
- **DST Handling**: Uses `ZoneInfo("Africa/Cairo")` (`config.yaml:10`) rather than a fixed `+02:00` offset, with explicit ambiguous (`fold=0`/`fold=1`) and nonexistent-time checks (`src/transformation.py:33-57`).
- **Verified DST Transitions (`_log_dst_transitions`, lines `61-76`)**: `2023-04-28` (`+02:00 -> +03:00`), `2023-10-27` (`+03:00 -> +02:00`), `2024-04-26` (`+02:00 -> +03:00`), `2024-11-01` (`+03:00 -> +02:00`), `2025-04-25` (`+02:00 -> +03:00`), `2025-10-31` (`+03:00 -> +02:00`).
- **Verified Boundary**: Cairo Fajr moves from `03:42 (EET)` → `01:42 UTC` (`2023-04-27`) to `04:41 (EEST)` → `01:41 UTC` (`2023-04-28`).

---

## 8. Transformation and Reshaping

**Status: `PASS`** (`src/transformation.py:106-167`)

- **Derived Features**: `weekday`, `year`, `month`, `day`, `hijri_day`, `hijri_month`, `hijri_year`, `hijri_month_name`, `is_ramadan` (`hijri_month == 9`), `day_length_minutes` (`(Maghrib_utc - Sunrise_utc) / 60`), `day_length_hours`.
- **Wide vs. Long**:
  - `calendar_transformed.csv`: `5,480 × 34` (1 row per `(city_id, gregorian_date)`).
  - `prayer_times_long.csv`: `32,880 × 19` (`6` prayer events per city-day: `Fajr` (1), `Sunrise` (2), `Dhuhr` (3), `Asr` (4), `Maghrib` (5), `Isha` (6), `0` duplicates).

---

## 9. Integration

**Status: `PASS`** (`src/integration.py:22-175`, `reports/integration_report.md`)

- **Merge 1 (`Cities -> Calendar`, `many_to_one` on `city_id`)**: `before=5,480`, `after=5,480`, `both=5,480`, `left_only=0`, `right_only=0`.
- **Merge 2 (`Holidays -> Calendar`, `many_to_one` on `gregorian_date == holiday_date`)**: `holidays_clean.csv` (`51` rows) aggregated by `holiday_date` (joining `2023-06-30` with `"; "` into `"30 June Day; Eid al-Adha (Day 3)"`) → `50` unique dates. Outer check: `before=5,480`, `after=5,480`, `both=250`, `left_only=5,230`, `right_only=0`.
- **Long Enrichment**: `32,880 -> 32,880` (`both=1,500`, `left_only=31,380`, `right_only=0`).
- **Auditability**: `holiday_matching_report.csv` (`51 × 7`) shows `matched_calendar=True` and `matched_city_days=5` for all `51` holiday rows.

---

## 10. Validation

**Status: `PASS`** (`src/validation.py:70-264`, `reports/validation_report.md`)

All **11** automated checks are independent, non-redundant gates and all **11 / 11** pass (`0` failing rows each):

| # | Check Name | Implementation (`src/validation.py`) | Dataset | Expected Condition | Result (Failing) | Outcome |
|---|---|---|---|---|---|---|
| 1 | `five_cities_present` | `_run_checks` (`L107-115`) | `daily_calendar` | `nunique(city_id) == 5` | `5` (`0`) | **PASS** |
| 2 | `complete_daily_coverage` | `_run_checks` (`L118-128`) | `daily_calendar` | `1,096` dates/city (`2023–2025`) | `0` missing (`0`) | **PASS** |
| 3 | `no_duplicate_city_days` | `_run_checks` (`L131-139`) | `daily_calendar` | `0` duplicate `(city_id, gregorian_date)` | `0` (`0`) | **PASS** |
| 4 | `prayer_chronological_order` | `_run_checks` (`L142-153`) | `daily_calendar` | `Fajr < Sunrise < Dhuhr < Asr < Maghrib < Isha` (UTC) | `0` violations (`0`) | **PASS** |
| 5 | `valid_time_bounds` | `_run_checks` (`L156-168`) | `daily_calendar` | All 12 local/UTC `HH:MM` match `00:00–23:59` | `0` invalid (`0`) | **PASS** |
| 6 | `no_null_primary_keys` | `_run_checks` (`L171-180`) | `daily_calendar` & `prayer_times_long` | `0` nulls in PK columns | `0` (`0`) | **PASS** |
| 7 | `long_wide_row_ratio` | `_run_checks` (`L183-192`) | `prayer_times_long` vs `daily_calendar` | `len(long) == 6 * len(wide)` | `32,880 == 32,880` (`0`) | **PASS** |
| 8 | `day_length_realistic_bounds` | `_run_checks` (`L195-204`) | `daily_calendar` | `540 <= day_length_minutes <= 900` | `607.00–851.00` (`0`) | **PASS** |
| 9 | `ramadan_flag_consistency` | `_run_checks` (`L207-215`) | `daily_calendar` | `is_ramadan == (hijri_month == 9)` | `0` mismatches (`0`) | **PASS** |
| 10 | `raw_to_final_reconciliation` | `_run_checks` (`L218-227`) | `MANIFEST` + `daily_calendar` + `aladhan_rejected` | `5,480 == 5,480 + 0` | `0` diff (`0`) | **PASS** |
| 11 | `geonames_source_reconciliation` | `check_geonames_reconciliation` (`L70-88, L230-238`) | `MANIFEST` + `cities_clean` + `scope_excluded` + `rejected` | `35,030 == 5 + 35,025 + 0` | `0` diff (`0`) | **PASS** |

*(Minor note: `src/validation.py:275` emits a `DtypeWarning` on column 19 when reading `prayer_times_long_integrated.csv` without `low_memory=False`.)*

---

## 11. Visualization

**Status: `PASS`** (`src/visualization.py:22-242`, `reports/visualization_notes.md`)

All 6 figures are generated automatically via `pandas.DataFrame.plot()` from `data/final/` and `data/raw/` (zero hardcoded values, zero pie charts, proper titles/axes/units/UTC labels):
1. `fig1_cairo_sunrise_sunset_utc.png` (Line): Cairo 2024 UTC Sunrise (`02:53 UTC` min on `2024-06-06`) & Maghrib (`17:00 UTC` max on `2024-06-22`).
2. `fig2_holidays_per_year.png` (Grouped Bar): `7` Fixed + `10` Movable per year (`2023–2025`).
3. `fig3_ramadan_day_length.png` (Bar): Mean Ramadan daylight `12.63 h` (`2023`) → `12.30 h` (`2024`) → `11.97 h` (`2025`).
4. `fig4_missing_values_before_after.png` (Horizontal Bar): `0.00%` missing across 11 core columns.
5. `fig5_day_length_distribution.png` (Box Plot): `day_length_minutes` `607.0`–`851.0` min (median `731.0`).
6. `fig6_merge_match_counts.png` (Bar): `250` `both`, `5,230` `left_only`, `0` `right_only`.

---

## 12. Publishing and Directory Structure

**Status: `PASS`**

Every mandatory component of the common submission skeleton (`Data_Wrangling_Project.pdf` p. 1) is present, `requirements.txt` pins all 8 packages (`pandas==2.2.3`, `requests==2.32.3`, `beautifulsoup4==4.12.3`, `lxml==5.3.0`, `openpyxl==3.1.5`, `matplotlib==3.9.2`, `PyYAML==6.0.2`, `tzdata==2024.2`), `logs/pipeline.log` uses UTC timestamps, `notebooks/` is unused by the pipeline, and all 4 final CSVs exist with non-trivial transformed/enriched schemas:
- `data/final/daily_calendar.csv`: `(5480, 42)`
- `data/final/prayer_times_long.csv`: `(32880, 21)`
- `data/final/holiday_matching_report.csv`: `(51, 7)`
- `data/final/data_dictionary.csv`: `(70, 6)`

---

## 13. README and Schedule

- **`README.md` (`PASS`)**: Follows all 8 required sections in exact order (`1. Question` through `8. Team roles`), matches verified row counts (`35,030 == 5 + 35,025 + 0`, `5,480`, `32,880`, `51`), documents `--offline`, `--fetch`, `--refresh`, and `TEAM25_CONTACT_EMAIL`, and aligns 6-member roles with `reports/defense_backbone.md` and `reports/Project25StudyandDefenseBackbone_FINAL.pdf`. *(Manual note: `Member 1`–`Member 6` placeholders still need real student names/IDs.)*
- **`schedule.md` (`PASS`)**: Provides both Linux/macOS `cron` and Windows Task Scheduler refresh plans plus retry/backoff/logging documentation.

---

## 14. Anti-Copy Compliance

- **Raw Integrity (`PASS`)**: Independently verified 3 raw files against `data/raw/MANIFEST.csv`:
  - `data/raw/geonames_EG.txt`: `3ea84bf64964efe87f5130c25dc7fc34cce17432b4802024dfe5445280a0de96` (`match=True`)
  - `data/raw/aladhan_cache/cairo_2024_01.json`: `f20387ee07aa0d4c751f009664d404b7799061b96f562bb72111ccf9a9de02a1` (`match=True`)
  - `data/raw/wikipedia_holidays.html`: `b4e143ce01ed5b3a26f589e858a7f942f47a0cf5dee9fc978f1e1683c91a97df` (`match=True`)
- **Offline Re-Run (`PASS`)**: Verified with zero network access (`exit 0`).
- **Personal Twist (`NOT VERIFIED`)**: `config.yaml` uses `top_n_cities: 5` and `years: [2023, 2024, 2025]`; no instructor-provided twist confirmation exists in the workspace.
- **Git History (`FAIL`)**: No `.git` repository exists.
- **Ethical Scraping (`PASS`)**: Fail-closed `robots.txt`, descriptive `User-Agent`, required real contact email for live requests, `1.1s` delay, caching, no logins, no PII.

---

## 15. Three-Row Traceability (Reproducible Seed `25`)

Selected reproducibly from `data/final/daily_calendar.csv` (`random.Random(25).sample(range(5480), 3)` → indices `[125, 1753, 3088]`):

1. **Row `idx=125` — PK `("360630", "2023-01-26")`**:
   - Raw GeoNames (`geonames_EG.txt`): `geonameid=360630`, `asciiname=Cairo`, `pop=9606916`, `tz=Africa/Cairo` → `cities_clean.csv` (`arabic_name="القاهرة"`, changelog `3.1a`, `3.1b`).
   - Raw AlAdhan (`data/raw/aladhan_cache/cairo_2023_01.json` day 26): `greg="26-01-2023"`, `Fajr="05:19 (EET)"`, `hijri="04-07-1444"` → `aladhan_clean.csv` (changelog `3.2a`, `3.2b`, `3.2c`).
   - Transformation/Integration: `ZoneInfo("Africa/Cairo")` (+02:00) → `Fajr="05:19"`, `Fajr_utc="2023-01-26T03:19:00Z"`, `day_length_minutes=638.0`, `is_holiday=False`. Final `prayer_times_long.csv` (`Fajr`): `local_time="05:19"`, `utc_time="03:19"`.
2. **Row `idx=1753` — PK `("349076", "2023-12-17")`**:
   - Raw GeoNames: `349076`, `Shubra al Khaymah`, `pop=1240289` → `cities_clean.csv` (`arabic_name="شبرا الخيمة"`).
   - Raw AlAdhan (`shubra_al_khaymah_2023_12.json` day 17): `greg="17-12-2023"`, `Fajr="05:12 (EET)"`, `hijri="04-06-1445"`.
   - Final `daily_calendar.csv`: `Fajr="05:12"`, `Fajr_utc="2023-12-17T03:12:00Z"`, `day_length_minutes=613.0`, `is_holiday=False`.
3. **Row `idx=3088` — PK `("349076", "2024-09-09")`**:
   - Raw GeoNames: `349076`, `Shubra al Khaymah`, `pop=1240289`.
   - Raw AlAdhan (`shubra_al_khaymah_2024_09.json` day 9, summer DST): `greg="09-09-2024"`, `Fajr="05:08 (EEST)"`, `hijri="06-03-1446"`.
   - Final `daily_calendar.csv`: `Fajr="05:08"`, `Fajr_utc="2024-09-09T02:08:00Z"` (+03:00 DST offset applied), `day_length_minutes=752.0`, `is_holiday=False`.

---

## 16. Git Contribution Evidence

**Status: `FAIL` (Submission Deficiency)**  
`git status; git log -n 5 --oneline` returned `fatal: not a git repository (or any of the parent directories): .git`. No authentic 6-member commit history exists; `reports/GIT_SUBMISSION_GUIDE.md` documents how the team can establish real contribution history without fabricating past commits.

---

## 17. Automated Test Results

- **Command**: `python -m pytest -v`
- **Result**: Exit code `0` — **18 passed**, `0` failed, `0` skipped in `1.54s`.
- **Coverage & Gaps**:
  - Well-tested: DST transitions, `(EET)`/`(EEST)` UTC conversion, Arabic extraction, Meeus Orthodox Easter, holiday aggregation, fuzzy matching, GeoNames `35,030` reconciliation + gate failure, fail-closed `robots.txt` (`403`/`404`/`500`/HTML/garbage/empty/disallow/missing+placeholder email), cache timestamp preservation, and SHA-256 tamper detection.
  - Gaps (non-blocking): No end-to-end integration test calling `run_integration()`, `run_validation()`, or `run_visualization()` directly inside `pytest` (though all three are exercised end-to-end by `python -m src.pipeline --offline` and the fresh-copy test); `test_cached_ingestion_preserves_timestamps_and_hash_failure_detected` combines 3 scenarios in one test method.

---

## 18. Full-Pipeline Execution Results

- **`python -m compileall -q src tests`**: Exit code `0`.
- **`pip check`**: Exited `1` due to unrelated global packages (`kubernetes`, `langchain-community`, `mlxtend`) conflicting with the project's pinned `requirements.txt` versions (`pyyaml 6.0.2`, `requests 2.32.3`, `matplotlib 3.9.2`, `pandas 2.2.3`).
- **`python -m src.pipeline --offline`**: Exit code `0`, `183/183` hashes verified, `11/11` validation gates passed, all 4 CSVs and 6 PNGs generated with zero network access.

---

## 19. Fresh-Copy Reproducibility Results

- **Location**: Disposable copy at `C:\Users\youha\AppData\Local\Temp\dw_fresh_copy_test` containing only `config.yaml`, `requirements.txt`, `README.md`, `schedule.md`, `src/`, `tests/`, and `data/raw/`.
- **Command**: `python -m src.pipeline --offline` (executed inside temp copy).
- **Result**: Exit code `0` (`Duration: 21s`), zero network requests, zero `D:\Youhanna` path dependencies:
  - `final/daily_calendar.csv`: `(5480, 42)`
  - `final/prayer_times_long.csv`: `(32880, 21)`
  - `final/holiday_matching_report.csv`: `(51, 7)`
  - `final/data_dictionary.csv`: `(70, 6)`
  - `reports/figures/`: `6` PNGs created.
- Temporary copy deleted after verification (`not tmp_root.exists() == True`).

---

## 20. Individual-Stage Execution Capability

**Status: `PASS`**  
`python -m src.pipeline --help` exposes `--stage {profiling,cleaning,transformation,integration,validation,visualization}`. Executed `python -m src.pipeline --stage validation` inside the fresh copy from saved interim data: exited `0` without downloading new data, supporting the examiner's "change a setting and rerun one stage" defense test.

---

## 21. Six Official Defense Questions and Code References

1. **Q1 (`"04:32 (EET)"` → UTC)**: `src/cleaning.py:31` (`TZ_BRACKET_RE`), `src/transformation.py:17-58` (`_to_utc_components`). Test: `tests/test_pipeline_features.py:32-60` (`test_strip_tz_bracket_and_convert_eet_eest`) → `02:32 UTC` (winter) / `01:32 UTC` (summer).
2. **Q2 (DST start day)**: `src/transformation.py:61-76` (`_log_dst_transitions`) + `ZoneInfo("Africa/Cairo")`. Test: `tests/test_pipeline_features.py:62-74` (`test_africa_cairo_dst_transition_dates`) → detects all 6 transitions (`2023-04-28`, `2023-10-27`, `2024-04-26`, `2024-11-01`, `2025-04-25`, `2025-10-31`); UTC curve in `fig1_cairo_sunrise_sunset_utc.png` stays smooth.
3. **Q3 (Movable holidays)**: `src/cleaning.py:50-60` (`_orthodox_easter_gregorian`) and `src/cleaning.py:473-670` (`clean_wikipedia_holidays`, offline `hijri_lookup` from `aladhan_clean.csv`). Test: `tests/test_pipeline_features.py:91-97` → `Sham El Nessim` (`2023-04-17`, `2024-05-06`, `2025-04-21`) and `51` rows in `holidays_clean.csv`.
4. **Q4 (Every city has every day once)**: `src/validation.py:107-139` (`five_cities_present`, `complete_daily_coverage`, `no_duplicate_city_days`). Command: `python -m src.pipeline --stage validation` → `5` cities, `0` missing, `0` duplicates (`reports/validation_report.md`).
5. **Q5 (Long vs. wide table)**: `src/transformation.py:127-166` (`run_transformation`), `src/validation.py:183-192` (`long_wide_row_ratio`). Long (`32,880 × 21`) is tidy per-prayer; wide (`5,480 × 42`) supports day-level joins, `day_length_minutes`, and chronological checks.
6. **Q6 (Ramadan day-length chart)**: `src/visualization.py:113-143` (`run_visualization`) + `reports/figures/fig3_ramadan_day_length.png` + `reports/visualization_notes.md`. Shows mean Ramadan daylight shifting from `12.63 h` (`2023`) → `12.30 h` (`2024`) → `11.97 h` (`2025`).

---

## 22. Remaining Defects

1. **HIGH (Manual/Submission)**: No `.git` repository or 6-member commit history.
2. **HIGH (Manual/Submission)**: `DSC_412_Group-Project_Cover_Sheet_HNU_Winter_2026.pdf` is blank (unticked Project 25, no Student IDs, Arabic names, or signatures), and `Member 1`–`Member 6` placeholders remain in `README.md`.
3. **MEDIUM (Technical/Assignment Scope)**: Official announced-holiday Hijri discrepancy comparison (`Data_Wrangling_Project.pdf` p. 4) is not implemented (no authoritative announced-date dataset).
4. **MEDIUM (Manual/Instructor)**: Grading rubric discrepancy (`10` marks in `Data_Wrangling_Project.pdf` vs. `15` marks on Cover Sheet) and `personal twist` evidence remain unverified.
5. **LOW (Technical)**: `DtypeWarning` at `src/validation.py:275` (`low_memory=False` omitted) and undated raw filenames for GeoNames/Wikipedia (`MANIFEST.csv` tracks `retrieved_at_utc` instead).

---

## 23. Final University Submission Readiness

- **Technical Codebase, Pipeline, Tests & Final Defense PDF**: **READY** (`reports/Project25StudyandDefenseBackbone_FINAL.pdf` is 6 pages, visually verified).
- **University Submission Package**: **PENDING MANUAL TEAM & INSTRUCTOR INPUT** (Cover Sheet, 6-member Git history, `TEAM25_CONTACT_EMAIL` for live refresh, personal twist confirmation, and 10 vs. 15 mark ruling).
