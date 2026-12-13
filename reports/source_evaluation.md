# Source Evaluation Report

| Source | Format | Reliability | Readability | Cleanliness | Longevity | Known Defects & Mitigations |
|---|---|---|---|---|---|---|
| **GeoNames Egypt (`EG.txt`)** | Tab-separated text (`.zip`) | High (established geographic gazetteer) | Moderate (no header row; 19 fixed columns) | Moderate (Arabic names packed in `alternatenames`) | High (stable dump URLs) | Assign column names from `readme.txt`; parse Arabic tokens via Unicode range regex. |
| **AlAdhan Prayer Times & Hijri API** | REST JSON API | High (widely used Islamic calendar API) | High (structured JSON per day) | Moderate (times include `(EET)`/`(EEST)` suffix; tabular `HJCoSA` Hijri dates can differ by $\pm 1$ day from official moon-sighting) | High (versioned `/v1/` endpoints) | Cache all 180 monthly responses locally; strip timezone suffix; document tabular Hijri limitation (no official moon-sighting comparison source in pipeline). |
| **Wikipedia: Public holidays in Egypt** | HTML page (scraped) | Moderate-High (community maintained, well-cited) | Moderate (2 separate tables: fixed vs. movable) | Low-Moderate (footnotes, date ranges, movable Hijri text) | Moderate (HTML structure can change) | Respect `robots.txt` + `User-Agent`; cache HTML once; resolve movable dates via Hijri calendar. |
