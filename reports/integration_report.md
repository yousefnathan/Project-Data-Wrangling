# Integration & Cardinality Report (Stage 5)

## 1. Merge Summary & Cardinality Validation

| Merge Step | Left Table | Right Table | Join Key | Cardinality | Rows Before | Rows After | `both` | `left_only` | `right_only` |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| **Merge 1** | `calendar_transformed` | `cities_clean` | `city_id` | `many_to_one` (`m:1`) | 5,480 | 5,480 | 5,480 | 0 | 0 |
| **Merge 2 (Outer Check)** | `calendar + cities` | `holidays_agg` | `gregorian_date == holiday_date` | `many_to_one` (`m:1`) | 5,480 | 5,480 | 250 | 5,230 | 0 |
| **Long Table Enrichment** | `prayer_times_long` | `holidays_agg` | `gregorian_date == holiday_date` | `many_to_one` (`m:1`) | 32,880 | 32,880 | 1,500 | 31,380 | 0 |

---

## 2. Holiday Aggregation & Overlap Handling

- **Raw Cleaned Holiday Rows**: 51 rows across 2023–2025
- **Unique Holiday Dates (after aggregation)**: 50 unique dates
- **Overlapping Holiday Dates Joined with `"; "`**: `2023-06-30` (prevents row duplication in the 5,480-row daily calendar)
- **Matched Calendar City-Days (`is_holiday == True`)**: 250 rows (50 unique dates × 5 cities)
- **Non-Holiday Calendar City-Days (`is_holiday == False`)**: 5,230 rows

### Unmatched Holidays (`right_only`)
None — all resolved 2023–2025 holiday dates matched the calendar.

---

## 3. Output Artifacts

- `data/interim/daily_calendar_integrated.csv`: 5,480 rows × 42 columns
- `data/interim/prayer_times_long_integrated.csv`: 32,880 rows × 21 columns
- `data/interim/holiday_matching_report.csv`: 51 rows × 7 columns
