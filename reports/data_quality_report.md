# Data Quality & Profiling Report (Stage 2)

Generated 100% offline from SHA-256 verified cached files in `data/raw/`.

## 1. Source Inventory & Dimensions

| Source | Scope | Raw Rows | Columns |
|---|---|---:|---:|
| **GeoNames Egypt (`geonames_EG.txt`)** | Full country dump (`EG.txt`); 5 top populated cities (`feature_class == 'P'`) selected, 35,025 valid records scope-excluded | 35,030 | 19 |
| **AlAdhan Prayer & Hijri Calendar** | 180 monthly JSONs (5 cities × 36 months) | 5,480 | 14 |
| **Wikipedia: Public holidays in Egypt** | Fixed table (7 rows) + Movable table (5 rows) | 12 | 5 |

---

## 2. GeoNames Source Reconciliation & Top-5 Cities Profiling

- **Total Raw GeoNames Records (`EG.txt`)**: 35,030
- **Selected Top-5 Cities (`feature_class == 'P'`)**: 5
- **Intentional Scope Exclusions** (`data/interim/geonames_scope_excluded.csv`): 35,025 valid out-of-scope records
  - Non-populated feature classes (`feature_class != 'P'`): 22,943
  - Duplicate `asciiname` among populated places (lower population): 1,669
  - Populated places outside top 5 by population: 10,413

Selected top 5 populated places (`feature_class == 'P'`) by population:

| `geonameid` | `asciiname` | `population` | `latitude` | `longitude` | `timezone` |
|---|---|---:|---:|---:|---|
| `360630` | Cairo | 9,606,916 | 30.06263 | 31.24967 | `Africa/Cairo` |
| `361058` | Alexandria | 5,263,542 | 31.20176 | 29.91582 | `Africa/Cairo` |
| `360995` | Giza | 4,367,343 | 30.00944 | 31.20861 | `Africa/Cairo` |
| `349076` | Shubra al Khaymah | 1,240,289 | 30.12511 | 31.25053 | `Africa/Cairo` |
| `358619` | Port Said | 780,515 | 31.26531 | 32.3019 | `Africa/Cairo` |

### GeoNames Missing Values (Top 5 Selected Cities)
| Column | Missing Count | Missing % |
|---|---:|---:|
| `geonameid` | 0 | 0.00% |
| `name` | 0 | 0.00% |
| `asciiname` | 0 | 0.00% |
| `alternatenames` | 0 | 0.00% |
| `latitude` | 0 | 0.00% |
| `longitude` | 0 | 0.00% |
| `feature_class` | 0 | 0.00% |
| `feature_code` | 0 | 0.00% |
| `country_code` | 0 | 0.00% |
| `cc2` | 5 | 100.00% |
| `admin1_code` | 0 | 0.00% |
| `admin2_code` | 5 | 100.00% |
| `admin3_code` | 5 | 100.00% |
| `admin4_code` | 5 | 100.00% |
| `population` | 0 | 0.00% |
| `elevation` | 5 | 100.00% |
| `dem` | 0 | 0.00% |
| `timezone` | 0 | 0.00% |
| `modification_date` | 0 | 0.00% |

---

## 3. AlAdhan Calendar Profiling

- **Date Range Coverage**: `2023-01-01` to `2025-12-31`
- **Duplicate `(city_id, gregorian_date_raw)` Rows**: **0**
- **Expected vs. Actual Days per City**: 1,096 expected days (2023: 365, 2024: 366 leap year, 2025: 365)

| City | `city_id` | Actual Days | Expected Days | Status |
|---|---|---:|---:|---|
| Cairo | `360630` | 1096 | 1096 | Complete |
| Alexandria | `361058` | 1096 | 1096 | Complete |
| Giza | `360995` | 1096 | 1096 | Complete |
| Shubra al Khaymah | `349076` | 1096 | 1096 | Complete |
| Port Said | `358619` | 1096 | 1096 | Complete |

### AlAdhan Missing Values
| Column | Missing Count | Missing % |
|---|---:|---:|
| `city_id` | 0 | 0.00% |
| `city_name` | 0 | 0.00% |
| `gregorian_date_raw` | 0 | 0.00% |
| `hijri_date_raw` | 0 | 0.00% |
| `hijri_day` | 0 | 0.00% |
| `hijri_month` | 0 | 0.00% |
| `hijri_month_name` | 0 | 0.00% |
| `hijri_year` | 0 | 0.00% |
| `Fajr` | 0 | 0.00% |
| `Sunrise` | 0 | 0.00% |
| `Dhuhr` | 0 | 0.00% |
| `Asr` | 0 | 0.00% |
| `Maghrib` | 0 | 0.00% |
| `Isha` | 0 | 0.00% |

---

## 4. Wikipedia Holidays Profiling

- **Fixed-Date Holidays Table**: 7 rows
- **Movable Holidays Table**: 5 rows
- **Rows with Footnote Markers (`[...]`) in `English name`**: 2

### Wikipedia Missing Values (Combined Tables)
| Column | Missing Count | Missing % |
|---|---:|---:|
| `Date` | 0 | 0.00% |
| `English name` | 0 | 0.00% |
| `Arabic name` | 0 | 0.00% |
| `Description` | 1 | 8.33% |
| `table_type` | 0 | 0.00% |

---

## 5. Observed Raw Data Defects

1. **Bracketed Timezone Suffixes in AlAdhan Prayer Times**:
   - All prayer time strings carry `(EET)` or `(EEST)` suffixes (e.g., `05:18 (EET)`, `04:41 (EEST)`), preventing direct time parsing without regex stripping and timezone label extraction.
2. **Packed Multilingual `alternatenames` in GeoNames**:
   - Arabic city names are embedded inside comma-separated multilingual strings alongside Latin/Cyrillic variants (e.g., `Al Qahirah,Al Qāhirah,CAI,Caire,Cairo,Cairu,Cairus,Caïro,El Caire,El Cairo,El Kahira,El Kahirah,El-Q...`).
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
