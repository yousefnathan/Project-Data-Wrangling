# Refresh Schedule & Operational Runbook

## 1. Refresh Cadence
- **Cache-Preserving Fetch (`--fetch`)**: Re-runs `python -m src.pipeline --fetch` to download only missing raw files while reusing existing local caches and preserving their original `retrieved_at_utc` timestamps.
- **Monthly Forced Refresh (1st of each month at 02:00 UTC)**: Runs `python -m src.pipeline --refresh` to force re-download of raw sources (updating `retrieved_at_utc` only for successfully downloaded files) and pick up updated Wikipedia holiday tables or GeoNames dumps. Requires a real team contact email in `config.yaml` (`http.contact_email`) or `TEAM25_CONTACT_EMAIL`.
- **Annual Refresh (December 15 at 03:00 UTC)**: Updates `scope.years` in `config.yaml` and runs `python -m src.pipeline --fetch` to cache the upcoming year's 60 monthly AlAdhan JSONs.

---

## 2. Linux / macOS (`cron`)
Add to `crontab -e`:
```cron
0 2 1 * * cd /path/to/Data\ Wrangling && /usr/bin/python3 -m src.pipeline --refresh >> logs/cron_pipeline.log 2>&1
```

---

## 3. Windows Task Scheduler
1. Open **Task Scheduler** → **Create Basic Task** (`Project25_Egypt_Calendar_Refresh`).
2. **Trigger**: Monthly, Day `1`, `02:00 AM`.
3. **Action**: Start a program:
   - **Program/script**: `python`
   - **Arguments**: `-m src.pipeline --refresh`
   - **Start in**: `D:\Youhanna\Data Wrangling`

---

## 4. Retry, Backoff & Failure Logging Plan
- **HTTP Retries & Rate Limiting** (`config.yaml` → `http:`): Every API/scrape request uses `max_retries: 3`, exponential backoff (`2.0s`, `4.0s`, `8.0s`), `timeout_seconds: 20`, and `request_delay_seconds: 1.1` with a descriptive `User-Agent` and a required real team contact email. Wikipedia scraping fails closed if `robots.txt` disallows or cannot be retrieved/parsed.
- **Integrity & Validation Gates**: `verify_manifest()` checks SHA-256 hashes of all 183 raw files before offline stages; Stage 6 (`src/validation.py`) halts publishing if any of the 11 validation checks fail.
- **Failure Logging**: All stages write UTC-stamped logs (`INFO`, `WARNING`, `ERROR`) to `logs/pipeline.log`. Scope-excluded GeoNames records are audited in `data/interim/geonames_scope_excluded.csv`, and invalid/rejected records are routed to `data/rejected/` with `reject_reason` rather than silently dropped.
