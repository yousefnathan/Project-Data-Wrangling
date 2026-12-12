# Validation Gate Report (Stage 6)

**Summary**: **11 / 11** automated checks passed.

| # | Check Name | Status | Failing Rows | Details |
|---:|---|---|---:|---|
| 1 | `five_cities_present` | **PASS** | 0 | Found 5 unique city_ids (expected 5). |
| 2 | `complete_daily_coverage` | **PASS** | 0 | Missing city-days across 2023-2025: 0 (expected 1096 days/city). |
| 3 | `no_duplicate_city_days` | **PASS** | 0 | Duplicate (city_id, gregorian_date) rows: 0. |
| 4 | `prayer_chronological_order` | **PASS** | 0 | Rows violating Fajr < Sunrise < Dhuhr < Asr < Maghrib < Isha (UTC): 0. |
| 5 | `valid_time_bounds` | **PASS** | 0 | Out-of-bounds HH:MM values across 12 local/UTC columns: 0. |
| 6 | `no_null_primary_keys` | **PASS** | 0 | Null PK cells: 0 (wide) + 0 (long) = 0. |
| 7 | `long_wide_row_ratio` | **PASS** | 0 | Long rows (32,880) vs 6 * wide rows (32,880). |
| 8 | `day_length_realistic_bounds` | **PASS** | 0 | Rows outside [540, 900] minutes: 0 (min=607.00, max=851.00). |
| 9 | `ramadan_flag_consistency` | **PASS** | 0 | Rows where is_ramadan != (hijri_month == 9): 0. |
| 10 | `raw_to_final_reconciliation` | **PASS** | 0 | Raw AlAdhan (5,480) == final (5,480) + rejected (0). |
| 11 | `geonames_source_reconciliation` | **PASS** | 0 | Raw GeoNames (35,030) == selected (5) + scope_excluded (35,025) + rejected (0). |
