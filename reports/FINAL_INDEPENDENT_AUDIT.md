# Project 25 — Final Independent QA Audit Report

**Audit Date (UTC):** 2026-12-13  
**Workspace:** `D:\Youhanna\DW_Project_Complete\DW Implementation\Data Wrangling`  
**Audit Mode:** Read-only verification (no source code, config, tests, or generated datasets modified; zero external network requests made)

---

## 1. Executive Verdict

**Overall Technical Pipeline Verdict: `PASS` (with `PARTIAL` / `FAIL` items on submission readiness & edge-case hardening)**

- **Independently Verified (`PASS`)**: The offline data pipeline (`python -m src.pipeline --offline`, exit code `0`), `183/183` SHA-256 raw manifest hashes, `35,030 == 5 + 35,025 + 0` 1-to-1 GeoNames row reconciliation, `11/11` validation gates, `14/14` pytest tests, all final dataset dimensions/schemas/DST conversions, and all 6 generated figures/reports are **independently verified**.
- **Newly Discovered (`PARTIAL` / `FAIL`)**:
  1. **`robots.txt` malformed/HTML parsing edge case (`PARTIAL`)**: Python's stdlib `urllib.robotparser.RobotFileParser.parse()` does not raise on HTML/garbage input (e.g., captive portal or error page returning `200 OK`) and defaults to `can_fetch(...) == True`. `src/ingestion.py` (`fetch_wikipedia_holidays`, lines 278–285) has no validation rejecting non-`robots.txt` HTML responses.
  2. **Stale static defense PDF (`FAIL`)**: `D:\Youhanna\DW_Project_Complete\DW Description\Project25StudyandDefenseBackbone.pdf` still contains the old inaccuracies (`hToGCalendar API`, `05:20 (EET) -> 03:20 UTC`, `182` manifest hashes, `10/10` validation gates, and mismatched team roles vs. `README.md`), because only `reports/defense_backbone.md` was updated.
  3. **Missing Git repository (`FAIL` vs. course rubric)**: `git status` fails (`fatal: not a git repository`), whereas `Data_Wrangling_Project.pdf` (Page 2, line 73) expects distributed Git commit history across all 6 team members.
  4. **`DtypeWarning` in `src/validation.py:275` (`PARTIAL`)**: Reading `data/interim/prayer_times_long_integrated.csv` emits a `DtypeWarning` on column 19 (`holiday_type`) due to mixed types without `low_memory=False`.
- **Still Unresolved (`NOT VERIFIED`)**:
  1. **Grading total discrepancy (10 vs. 15 marks)**: `Data_Wrangling_Project.pdf` (Page 2, lines 93–114) specifies `10` total marks, while `DSC_412_Group-Project_Cover_Sheet_HNU_Winter_2026.pdf` (Page 1, lines 28–36) specifies `15` total marks. No official instructor resolution exists in the workspace.
  2. **Blank Cover Sheet & unconfigured `http.contact_email`**: `DSC_412_Group-Project_Cover_Sheet_HNU_Winter_2026.pdf` has no ticked project checkbox, student IDs, Arabic names, or signatures; `config.yaml:63` (`http.contact_email`) is intentionally blank (`""`) and must be populated with a real team email before live `--refresh` or uncached `--fetch`.

---

## 2. Workspace Integrity

| Check | Status | Finding | Evidence |
|---|---|---|---|
| Directory structure & core files | **PASS** *(Independently verified)* | Complete submission skeleton present: `config.yaml`, `requirements.txt`, `README.md`, `schedule.md`, `src/`, `tests/`, `data/{raw,interim,rejected,final}`, `reports/figures/`, `logs/pipeline.log`. | Workspace listing |
| Git repository & commit history | **FAIL** *(Newly discovered)* | Not a Git repository (`fatal: not a git repository`). Course pack (`Data_Wrangling_Project.pdf` p. 2) requires commits from all 6 members. | `git status; git log -n 5` |
| Stale / placeholder files | **PASS** *(Independently verified)* | Zero `.gitkeep` files remain; all reports and figures regenerated on `2026-12-13`. | `Get-ChildItem -Force -Recurse` |
| Parent deliverables present | **PASS** *(Independently verified)* | `Data_Wrangling_Project.pdf`, `DSC_412_Group-Project_Cover_Sheet_HNU_Winter_2026.pdf`, and `Project25StudyandDefenseBackbone.pdf` located in `D:\Youhanna\DW_Project_Complete\DW Description\`. | Parent directory listing |

---

## 3. GeoNames Reconciliation Results

**Status: `PASS` *(Previously implemented, independently verified)***

Inspected `src/cleaning.py:88-222` (`clean_geonames`), `src/profiling.py:22-54` (`_load_geonames_raw`, `_load_geonames_top_cities`), `src/validation.py:70-88` (`check_geonames_reconciliation`), and `tests/test_reconciliation_and_provenance.py:22-48`:

- **Row-level 1-to-1 identity verification** (keyed on unique `geonameid` across all `35,030` rows of `data/raw/geonames_EG.txt`):
  - Raw records: **35,030** (`35,030` unique `geonameid`s)
  - Selected cities (`data/interim/cities_clean.csv`): **5** (`Cairo`, `Alexandria`, `Giza`, `Shubra al Khaymah`, `Port Said`)
  - Scope-excluded (`data/interim/geonames_scope_excluded.csv`): **35,025**
    - `non_populated_feature_class`: `22,943`
    - `outside_top_n_population`: `10,413`
    - `duplicate_asciiname_lower_population`: `1,669`
  - Rejected (`data/rejected/geonames_rejected.csv`): **0**
- **Set-disjointness & completeness**:
  - Pairwise overlaps (`selected ∩ excluded`, `selected ∩ rejected`, `excluded ∩ rejected`): **0**
  - Missing from outputs: **0**; Extra in outputs: **0**
  - `raw_rows (35,030) == selected (5) + scope_excluded (35,025) + rejected (0)` holds at both count and record-ID levels.
- **Gate failure verification**: `check_geonames_reconciliation(35030, 5, 35024, 0)` returns `passed=False, failing_rows=1`.

---

## 4. Scraper Security Results

**Status: `PARTIAL` *(Previously implemented; 7/8 checks verified, 1 parsing edge case newly discovered)***

Inspected `src/ingestion.py:33-118` and `268-308`, and verified with mocked HTTP responses (zero external network calls):

| # | Security / Ethics Requirement | Status | Verification Evidence |
|---|---|---|---|
| 1 | Allowed `robots.txt` permits scraping | **PASS** | `test_allowed_url_fetches_and_caches`: `2` `session.get` calls (`robots.txt` then target), HTML cached. |
| 2 | Disallowed `robots.txt` raises `PermissionError` | **PASS** | `test_disallowed_url_raises_permission_error_without_target_request`: raises `PermissionError`. |
| 3 | `robots.txt` retrieval failure stops scraping | **PASS** | `test_failed_robots_request_aborts_without_target_request`: raises `RuntimeError` on `ConnectionError`. |
| 4 | `robots.txt` parsing failure stops scraping | **PARTIAL** | `try...except` around `rp.parse(...)` (`src/ingestion.py:280-286`) catches raised exceptions, **but** independent test showed `RobotFileParser.parse("<html><body>Not robots.txt</body></html>".splitlines())` does not raise and returns `can_fetch == True` (newly discovered). |
| 5 | No target-page request after failed check | **PASS** | Verified `session.get.call_count == 1` (only `robots_url`) in both disallowed and failed-fetch tests. |
| 6 | Missing contact email prevents live scraping | **PASS** | Independent mocked test with `contact_email=""` raised `ValueError` with `0` HTTP calls. |
| 7 | Placeholder email (`example.edu`) rejected | **PASS** | `test_example_email_rejected` (`team25.dw@example.edu` raises `ValueError`). |
| 8 | Existing local cache usable offline | **PASS** | `test_existing_cache_skips_http_requests`: returns `(cache_file, 2, 1, 1, False)` with `0` HTTP calls. |
| 9 | Retry & polite delay preserved | **PASS** | Independent mocked test on `_request_with_retries`: exponential backoff `2.0s` before retry + `1.1s` polite delay after success. |

---

## 5. Provenance and Manifest Results

**Status: `PASS` *(Previously implemented, independently verified)***

Inspected `data/raw/MANIFEST.csv` and all files under `data/raw/`:

- **Artifact completeness**: **183** entries in `MANIFEST.csv`, **0** duplicate file entries, **0** missing files, **0** unlisted files in `data/raw/`, and **0** SHA-256 hash mismatches:
  - `data/raw/geonames_EG.zip` (`rows=0`, `retrieved_at_utc=2026-12-07T22:37:25Z`)
  - `data/raw/geonames_EG.txt` (`rows=35030`, `retrieved_at_utc=2026-12-07T22:40:33Z`)
  - `180` files in `data/raw/aladhan_cache/*.json` (5 cities × 36 months)
  - `data/raw/wikipedia_holidays.html` (`rows=12`, note: `7 fixed + 5 movable source-table records`, `retrieved_at_utc=2026-12-07T22:44:16Z`)
- **Timestamp & refresh semantics**:
  - `run_ingestion(..., refresh=False)` preserves `retrieved_at_utc` for reused caches.
  - `run_ingestion(..., refresh=True)` updates `retrieved_at_utc` only for newly downloaded files.
  - **Edge-case note**: Downloads write to disk only after `_request_with_retries` succeeds, and `MANIFEST.csv` is written at the end of `run_ingestion`; however, if `--refresh` fails mid-run (e.g. on file 50 of 180), `MANIFEST.csv` stays unchanged while files 1–49 on disk would have updated contents until a subsequent `--fetch`/`--refresh` completes.
- **Row-count consistency**: `35,030` TSV lines for `geonames_EG.txt`, `28–31` daily JSON entries for AlAdhan, `12` source-table data rows for Wikipedia HTML, and `0` for the binary `.zip` archive (avoiding double-counting `geonames_EG.txt`).

---

## 6. Test Execution Evidence

**Status: `PASS` *(Independently verified)***

- **Command**: `python -m pytest -v`
- **Exit Code**: `0`
- **Results**: **14 passed**, **0 failed**, **0 skipped** in `2.34s` (`tests/test_pipeline_features.py`: 6 tests; `tests/test_reconciliation_and_provenance.py`: 8 tests).
- **Coverage quality assessment**:
  - `test_pipeline_features.py` tests core regex/UTC/DST/Meeus/fuzzy-match/aggregation logic.
  - `test_reconciliation_and_provenance.py` tests actual snapshot files (`35,030`/`5`/`35,025`/`0`), gate failure on missing records, mocked HTTP `robots.txt` allow/disallow/error, placeholder email rejection, cache reuse timestamp preservation, `--refresh` timestamp updates, and SHA-256 tamper failure.
  - **Gap noted**: `test_cached_ingestion_preserves_timestamps_and_hash_failure_detected` bundles `refresh=False`, `refresh=True`, and tamper detection into one test method (which is why pytest reports 14 tests rather than 15), and there is no unit test for malformed HTML `robots.txt` responses.

---

## 7. Pipeline Execution Evidence

**Status: `PASS` *(Independently verified)***

- **Command**: `python -m src.pipeline --offline`
- **Exit Code**: `0`
- **Network access**: None (`--offline` mode; reads only local `data/raw/`).
- **Manifest hashes verified**: **183 / 183** OK (verified twice: once in `pipeline.py:76` and in `profiling.py:155` / `cleaning.py:680`).
- **Validation gates passed**: **11 / 11** (`reports/validation_report.md`).
- **Published dataset dimensions**:
  - `data/final/daily_calendar.csv`: `5,480` rows × `42` columns
  - `data/final/prayer_times_long.csv`: `32,880` rows × `21` columns
  - `data/final/holiday_matching_report.csv`: `51` rows × `7` columns
  - `data/final/data_dictionary.csv`: `70` rows × `6` columns
- **Warnings observed**:
  1. `WARNING | cleaning`: Expected reminder that AlAdhan `HJCoSA` tabular Hijri dates may differ by ±1 day from official moon-sighting dates.
  2. `DtypeWarning` at `src/validation.py:275`: `Columns (19) have mixed types. Specify dtype option on import or set low_memory=False.` when reading `prayer_times_long_integrated.csv`.

---

## 8. Data Correctness

**Status: `PASS` *(Independently verified)***

- **Date & City Coverage**: `2023-01-01` to `2025-12-31` (`1,096` unique dates × `5` unique cities = `5,480` rows).
- **Primary Keys & Referential Integrity**:
  - `0` duplicate `(city_id, gregorian_date)` in `daily_calendar.csv`.
  - `0` duplicate `(city_id, gregorian_date, prayer_name)` in `prayer_times_long.csv`.
  - `100%` of `(city_id, gregorian_date)` pairs in `prayer_times_long.csv` exist in `daily_calendar.csv` (`0` orphans).
- **DST Transitions (`Africa/Cairo` → `UTC`)**: Verified across all 6 transition dates (`2023-04-28`, `2023-10-27`, `2024-04-26`, `2024-11-01`, `2025-04-25`, `2025-10-31`). Example: Cairo Fajr moves smoothly from `03:42 (EET)` → `01:42 UTC` (`2023-04-27`) to `04:41 (EEST)` → `01:41 UTC` (`2023-04-28`).
- **Holidays**: `51/51` rows in `holiday_matching_report.csv` have `matched_calendar=True`; `daily_calendar.csv` has `250` holiday city-days (`is_holiday=True`) and `5,230` non-holiday city-days (`is_holiday=False`).
- **Independent Cairo `2024-01-15` Fajr Trace**:
  - Raw (`data/raw/aladhan_cache/cairo_2024_01.json`, index 14): `15-01-2024` → `Fajr: "05:21 (EET)"`
  - Final wide (`data/final/daily_calendar.csv`): `Fajr="05:21"`, `Fajr_utc_hhmm="03:21"`
  - Final long (`data/final/prayer_times_long.csv`): `local_time="05:21"`, `utc_time="03:21"`, `utc_datetime="2024-01-15T03:21:00Z"`

---

## 9. Visualization and Report Correctness

**Status: `PASS` *(Independently verified)***

All 6 PNG figures in `reports/figures/` were inspected visually and cross-checked against `data/final/daily_calendar.csv`:

- `fig1_cairo_sunrise_sunset_utc.png`: Smooth UTC curves; min Cairo 2024 Sunrise `02:53 UTC` (`2024-06-06`), max Maghrib `17:00 UTC` (`2024-06-22`) — matches CSVs and `visualization_notes.md:5`.
- `fig2_holidays_per_year.png`: `7` fixed + `10` movable per year (`2023–2025`) — matches `holiday_matching_report.csv`.
- `fig3_ramadan_day_length.png`: Mean Ramadan daylight `12.63h` (`2023`), `12.30h` (`2024`), `11.97h` (`2025`) — matches CSVs.
- `fig4_missing_values_before_after.png`: `0.00%` missing across 11 core AlAdhan/calendar columns — matches `data_quality_report.md` and final CSV.
- `fig5_day_length_distribution.png`: `day_length_minutes` min `607.0`, median `731.0`, max `851.0` — matches CSVs.
- `fig6_merge_match_counts.png`: `250` `both`, `5,230` `left_only`, `0` `right_only` — matches `integration_report.md:8`.
- **Consistency**: `reports/data_quality_report.md:105` (`Description` missing = `1` / `8.33%`) and line 120 (`Labour Day` missing `Description`) are now consistent. `reports/source_evaluation.md` no longer claims unimplemented Hijri discrepancy logging.

---

## 10. Defense and Submission Readiness

| Item | Status | Finding |
|---|---|---|
| `Project25StudyandDefenseBackbone.pdf` vs. `reports/defense_backbone.md` | **FAIL** *(Still unresolved)* | The PDF in `DW Description/` was not regenerated and still contains stale claims (`hToGCalendar API`, `05:20 (EET)`, `182` hashes, `10/10` gates, mismatched roles). `reports/defense_backbone.md` is accurate and supersedes it. |
| AlAdhan movable-holiday explanation (`README.md`, `defense_backbone.md`) | **PASS** *(Independently verified)* | Accurately describes offline Hijri lookup from cached AlAdhan monthly JSONs + Meeus Orthodox Easter. |
| Cairo `2024-01-15` Fajr example | **PASS** *(Independently verified)* | `05:21 (EET) → 03:21 UTC` verified in `reports/defense_backbone.md`. |
| 6-member role consistency | **PASS** *(Independently verified)* | `README.md` and `reports/defense_backbone.md` are aligned. *(Note: `Data_Wrangling_Project.pdf` p. 1 lists a generic template with different role boundaries.)* |
| Grading discrepancy (10 vs. 15 marks) | **NOT VERIFIED** *(Still unresolved)* | `Data_Wrangling_Project.pdf` p. 2 states `10` total marks; `DSC_412_Group-Project_Cover_Sheet_HNU_Winter_2026.pdf` states `15` total marks. No instructor ruling is present. |
| Official Cover Sheet (`DSC_412_Group-Project_Cover_Sheet_HNU_Winter_2026.pdf`) | **FAIL** *(Still unresolved)* | Project `25)` checkbox is unticked; all 6 Student IDs, Arabic names, and signatures are blank. |

---

## 11. Remaining Defects Ranked by Severity

1. **HIGH — Incomplete Cover Sheet & Missing Git History (`Data_Wrangling_Project.pdf` submission requirements)**: `DSC_412_Group-Project_Cover_Sheet_HNU_Winter_2026.pdf` has no ticked project, student IDs, Arabic names, or signatures; workspace is not a Git repository.
2. **HIGH — Stale `Project25StudyandDefenseBackbone.pdf`**: External PDF still carries superseded technical claims (`hToGCalendar`, `05:20`, `182` hashes, `10/10` gates, old roles) unless replaced or re-exported from `reports/defense_backbone.md`.
3. **MEDIUM — Unresolved Grading Rubric Discrepancy (10 vs. 15 marks)**: Conflicting totals between course project PDF and official cover sheet.
4. **MEDIUM — `robots.txt` Non-Robots HTML Response Edge Case (`src/ingestion.py:280-286`)**: Stdlib `RobotFileParser.parse()` silently returns `can_fetch == True` on HTML error/captive-portal pages instead of failing closed.
5. **LOW — `DtypeWarning` in `src/validation.py:275` & `config.yaml:63` Blank Contact Email**: Missing `low_memory=False` on `prayer_times_long_integrated.csv` read; `http.contact_email` must be filled with a real team email before live `--refresh`.

---

## 12. Exact Recommended Next Actions (Manual / Post-Audit)

1. **Complete Official Cover Sheet**: Tick `25) Egypt Calendar, Holidays & Prayer Times` and fill in all 6 Student IDs (ascending), Full Names in Arabic, and handwritten attendance signatures on `DSC_412_Group-Project_Cover_Sheet_HNU_Winter_2026.pdf`.
2. **Confirm Grading Scale with Instructor**: Ask the DSC 412 instructor whether the `10`-mark (`Data_Wrangling_Project.pdf`) or `15`-mark (`Cover Sheet`) rubric governs final grading.
3. **Use/Export Audited Defense Reference**: Present from `reports/defense_backbone.md` (or re-export `Project25StudyandDefenseBackbone.pdf` from it) so no stale claims remain in printed/PDF study materials.
4. **Initialize Git & Set Real Team Email Before Live Fetch**: If required by submission rules, initialize Git history and configure a real team email in `config.yaml` (`http.contact_email`) before running `python -m src.pipeline --refresh`.
5. **Optional Code Hardening (Next Dev Pass)**: Reject HTML/non-`User-agent` responses in `fetch_wikipedia_holidays` before `rp.parse()` and pass `low_memory=False` in `src/validation.py:275`.
