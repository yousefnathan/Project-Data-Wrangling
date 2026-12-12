# Visualization Notes (Stage 7)

## Figure 1: Cairo Sunrise and Sunset (Maghrib) in UTC (2024)
![Fig 1](figures/fig1_cairo_sunrise_sunset_utc.png)
- **Finding**: In UTC, Cairo's 2024 sunrise ranges down to `02:53 UTC` on `2024-06-06` and sunset peaks at `17:00 UTC` on `2024-06-22`, showing smooth seasonal curves with zero DST jumps.

## Figure 2: Public Holidays per Year (Fixed vs. Movable)
![Fig 2](figures/fig2_holidays_per_year.png)
- **Finding**: Each year from 2023 to 2025 has 7 fixed national holiday-days and 10 movable religious/Coptic holiday-days (17 total holiday-days per year, 51 across 3 years).

## Figure 3: Mean Ramadan Day Length by Year (2023–2025)
![Fig 3](figures/fig3_ramadan_day_length.png)
- **Finding**: As the lunar Hijri calendar shifts ~11 days earlier each Gregorian year, mean Ramadan daylight decreases from 12.63 hours in 2023 to 12.30 hours in 2024 and 11.97 hours in 2025.

## Figure 4: Missing Values (%) Before vs. After Cleaning
![Fig 4](figures/fig4_missing_values_before_after.png)
- **Finding**: All 11 core calendar and prayer columns exhibit 0.00% missing values in the raw AlAdhan cache and 0.00% missing values in the final published daily calendar.

## Figure 5: Day Length Distribution (Minutes) Before vs. After Cleaning
![Fig 5](figures/fig5_day_length_distribution.png)
- **Finding**: Across all 5,480 city-days, `day_length_minutes` spans from 607.0 to 851.0 minutes (median 731.0 min), well within realistic bounds for Egypt's latitudes.

## Figure 6: Holidays-to-Calendar Merge Match Counts
![Fig 6](figures/fig6_merge_match_counts.png)
- **Finding**: Of the 5,480 city-days, 250 (`both`) fall on Egyptian public holidays and 5,230 (`left_only`) are non-holiday days, with 0 unmatched holidays (`right_only`).
