"""Stage 1: Ethical Ingestion, Local Caching, SHA-256 Manifest, and Source Evaluation."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.robotparser
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from bs4 import BeautifulSoup

from src.utils import (
    compute_sha256,
    ensure_directories,
    get_project_root,
    load_config,
    setup_logger,
    utc_now_iso,
)


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DISALLOWED_EMAIL_DOMAINS = {"example.edu", "example.com", "example.org", "test.com", "invalid"}


def _resolve_user_agent(cfg: dict[str, Any]) -> str:
    """Build a descriptive User-Agent and require a real team contact email for live requests."""
    http_cfg = cfg.get("http", {})
    base_ua = str(http_cfg.get("user_agent", "HNU-DataWrangling-Team25/1.0")).strip()
    env_email = os.environ.get("TEAM25_CONTACT_EMAIL", "").strip()
    cfg_email = str(http_cfg.get("contact_email", "")).strip()

    embedded_match = re.search(r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})", base_ua)
    email = env_email or cfg_email or (embedded_match.group(1) if embedded_match else "")

    if not email or not EMAIL_RE.match(email):
        raise ValueError(
            "A real team contact email is required in config.yaml (http.contact_email or http.user_agent) "
            "or TEAM25_CONTACT_EMAIL before live scraping."
        )
    domain = email.split("@", 1)[1].lower()
    if domain in DISALLOWED_EMAIL_DOMAINS or domain.endswith(".example"):
        raise ValueError(
            f"Placeholder contact email '{email}' is not allowed; configure a real team contact email."
        )

    if embedded_match and not env_email and not cfg_email:
        return base_ua
    if embedded_match:
        return re.sub(r"\(contact:[^)]+\)", f"(contact: {email})", base_ua)
    return f"{base_ua} (contact: {email})"


def _load_existing_manifest(manifest_path: Path) -> dict[str, dict[str, Any]]:
    """Load existing MANIFEST.csv keyed by relative file path, if present."""
    if not manifest_path.exists():
        return {}
    df = pd.read_csv(manifest_path, dtype=str, keep_default_na=False)
    return {str(row["file"]): row.to_dict() for _, row in df.iterrows()}


def _preserved_timestamp(
    rel_path: str,
    file_path: Path,
    existing_manifest: dict[str, dict[str, Any]] | None,
) -> str:
    """Return preserved retrieved_at_utc from MANIFEST.csv or file mtime when reusing a cache."""
    if existing_manifest and rel_path in existing_manifest:
        ts = str(existing_manifest[rel_path].get("retrieved_at_utc", "")).strip()
        if ts:
            return ts
    mtime = datetime.fromtimestamp(file_path.stat().st_mtime, tz=timezone.utc)
    return mtime.strftime("%Y-%m-%dT%H:%M:%SZ")


def _request_with_retries(
    session: requests.Session,
    url: str,
    cfg: dict[str, Any],
    logger: Any,
    params: dict[str, Any] | None = None,
) -> requests.Response:
    """Perform an HTTP GET with timeout, exponential backoff retries, and polite delay."""
    http_cfg = cfg["http"]
    timeout = http_cfg["timeout_seconds"]
    max_retries = http_cfg["max_retries"]
    backoff = http_cfg["backoff_seconds"]
    delay = http_cfg["request_delay_seconds"]

    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            resp = session.get(url, params=params, timeout=timeout)
            resp.raise_for_status()
            time.sleep(delay)
            return resp
        except requests.RequestException as exc:
            last_exc = exc
            wait_time = backoff * (2 ** (attempt - 1))
            logger.warning(
                "Request failed (%s) [attempt %d/%d] for %s; retrying in %.1fs",
                exc,
                attempt,
                max_retries,
                url,
                wait_time,
            )
            time.sleep(wait_time)

    raise RuntimeError(f"Failed to fetch {url} after {max_retries} attempts: {last_exc}")


def fetch_geonames(
    session: requests.Session,
    cfg: dict[str, Any],
    logger: Any,
    refresh: bool = False,
) -> tuple[Path, Path, int, bool, bool]:
    """Download GeoNames EG.zip (if needed or refreshed), extract EG.txt, and return paths + counts."""
    root = get_project_root()
    raw_dir = root / cfg["paths"]["raw_dir"]
    zip_path = raw_dir / cfg["sources"]["geonames"]["zip_filename"]
    txt_path = raw_dir / cfg["sources"]["geonames"]["txt_filename"]

    zip_downloaded = False
    txt_downloaded = False

    if refresh or not zip_path.exists():
        logger.info("Downloading GeoNames EG.zip from %s", cfg["sources"]["geonames"]["url"])
        resp = _request_with_retries(session, cfg["sources"]["geonames"]["url"], cfg, logger)
        zip_path.write_bytes(resp.content)
        zip_downloaded = True
    else:
        logger.info("Using cached GeoNames zip: %s", zip_path)

    if zip_downloaded or not txt_path.exists():
        with zipfile.ZipFile(zip_path, "r") as zf:
            if "EG.txt" not in zf.namelist():
                raise FileNotFoundError("EG.txt not found inside downloaded GeoNames archive.")
            txt_path.write_bytes(zf.read("EG.txt"))
        txt_downloaded = True

    row_count = sum(1 for _ in open(txt_path, "r", encoding="utf-8"))
    logger.info("GeoNames raw snapshot ready: %s (%d rows)", txt_path.name, row_count)
    return zip_path, txt_path, row_count, zip_downloaded, txt_downloaded


def select_top_cities(cfg: dict[str, Any], txt_path: Path, logger: Any) -> pd.DataFrame:
    """Read GeoNames EG.txt with readme schema and select the top N populated places by population."""
    cols = cfg["sources"]["geonames"]["columns"]
    df = pd.read_csv(
        txt_path,
        sep="\t",
        header=None,
        names=cols,
        dtype=str,
        keep_default_na=False,
        na_values=[""],
    )
    df["population"] = pd.to_numeric(df["population"], errors="coerce").fillna(0).astype(int)
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")

    top_n = int(cfg["scope"].get("top_n_cities", 5))
    result = (
        df[df["feature_class"] == "P"]
        .sort_values("population", ascending=False)
        .drop_duplicates(subset=["asciiname"])
        .head(top_n)
        .reset_index(drop=True)
    )
    selected_summary = ", ".join(
        f"{row['asciiname']} ({row['population']:,})" for _, row in result.iterrows()
    )
    logger.info("Selected top %d cities from GeoNames: %s", len(result), selected_summary)
    return result


def fetch_aladhan_calendar(
    session: requests.Session,
    cities_df: pd.DataFrame,
    cfg: dict[str, Any],
    logger: Any,
    sample_only: bool = False,
    refresh: bool = False,
    existing_manifest: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Fetch AlAdhan monthly prayer & Hijri calendar JSONs with local file caching."""
    root = get_project_root()
    cache_dir = root / cfg["sources"]["aladhan"]["cache_dir"]
    url_tmpl = cfg["sources"]["aladhan"]["calendar_url_template"]
    method = cfg["sources"]["aladhan"]["method"]

    years = cfg["scope"]["years"][:1] if sample_only else cfg["scope"]["years"]
    months = [1] if sample_only else list(range(1, 13))
    cities_iter = cities_df.iloc[:1] if sample_only else cities_df

    manifest_entries: list[dict[str, Any]] = []
    for _, city in cities_iter.iterrows():
        city_name = str(city["asciiname"])
        city_slug = (
            city_name.lower()
            .replace("'", "")
            .replace(" ", "_")
            .replace("-", "_")
        )
        lat = float(city["latitude"])
        lon = float(city["longitude"])

        for year in years:
            for month in months:
                cache_file = cache_dir / f"{city_slug}_{year}_{month:02d}.json"
                rel_path = cache_file.relative_to(root).as_posix()
                url = url_tmpl.format(year=year, month=month)
                params = {"latitude": lat, "longitude": lon, "method": method}

                if refresh or not cache_file.exists():
                    logger.info("Fetching AlAdhan %s %d-%02d", city_name, year, month)
                    resp = _request_with_retries(session, url, cfg, logger, params=params)
                    cache_file.write_text(resp.text, encoding="utf-8")
                    retrieved_at = utc_now_iso()
                else:
                    logger.debug("Using cached AlAdhan file: %s", cache_file.name)
                    retrieved_at = _preserved_timestamp(rel_path, cache_file, existing_manifest)

                payload = json.loads(cache_file.read_text(encoding="utf-8"))
                days_count = len(payload.get("data", []))
                manifest_entries.append(
                    {
                        "file": rel_path,
                        "source_url": f"{url}?latitude={lat}&longitude={lon}&method={method}",
                        "retrieved_at_utc": retrieved_at,
                        "sha256": compute_sha256(cache_file),
                        "rows": days_count,
                        "notes": f"AlAdhan monthly JSON ({city_name} {year}-{month:02d})",
                    }
                )
    logger.info("AlAdhan ingestion complete (%d monthly JSON files).", len(manifest_entries))
    return manifest_entries


RECOGNIZED_ROBOTS_DIRECTIVES = {
    "user-agent",
    "allow",
    "disallow",
    "crawl-delay",
    "sitemap",
    "host",
    "request-rate",
    "visit-time",
    "clean-param",
}
HTML_BODY_RE = re.compile(r"^\s*(?:<!doctype\s+html|<html\b|<head\b|<body\b|<title\b|<script\b|<div\b)", re.IGNORECASE)


def _validate_and_parse_robots(robots_resp: Any) -> urllib.robotparser.RobotFileParser:
    """Validate HTTP status, headers, and body of robots.txt before parsing; fail closed on HTML/garbage."""
    status_code = getattr(robots_resp, "status_code", 200)
    if isinstance(status_code, int) and status_code >= 400:
        raise RuntimeError(f"robots.txt returned HTTP {status_code}")

    headers = getattr(robots_resp, "headers", None) or {}
    content_type = ""
    if hasattr(headers, "get"):
        content_type = str(headers.get("Content-Type") or headers.get("content-type") or "").lower()
    if "text/html" in content_type or "application/xhtml" in content_type:
        raise ValueError(f"Unexpected HTML Content-Type for robots.txt: {content_type}")

    text = str(getattr(robots_resp, "text", "") or "")
    stripped_text = text.lstrip("\ufeff \t\r\n")
    if not stripped_text:
        raise ValueError("Empty robots.txt response; permission cannot be established.")

    if HTML_BODY_RE.search(stripped_text) or "<html" in stripped_text[:500].lower():
        raise ValueError("robots.txt response body appears to be HTML.")

    raw_lines = text.splitlines()
    has_user_agent = False
    for line in raw_lines:
        # Strip inline comments and whitespace
        no_comment = line.split("#", 1)[0].strip()
        if not no_comment:
            continue
        if ":" not in no_comment:
            raise ValueError(f"Malformed robots.txt line (missing ':'): {no_comment[:80]}")
        field, value = no_comment.split(":", 1)
        field_key = field.strip().lower()
        if field_key not in RECOGNIZED_ROBOTS_DIRECTIVES:
            raise ValueError(f"Unrecognized robots.txt directive '{field.strip()}'")
        if field_key == "user-agent" and value.strip():
            has_user_agent = True

    if not has_user_agent:
        raise ValueError("robots.txt contains no User-agent group; permission cannot be established.")

    rp = urllib.robotparser.RobotFileParser()
    rp.parse(raw_lines)
    return rp


def _count_wikipedia_table_records(html_text: str) -> tuple[int, int]:
    """Count fixed and movable source-table data rows in Wikipedia holidays HTML."""
    soup = BeautifulSoup(html_text, "html.parser")
    wikitables = soup.find_all("table", class_="wikitable")
    if len(wikitables) < 2:
        raise ValueError(f"Expected at least 2 wikitables in Wikipedia HTML, found {len(wikitables)}")

    def _count_rows(table_tag: Any) -> int:
        count = 0
        for idx, tr in enumerate(table_tag.find_all("tr")):
            if idx == 0:
                continue
            if tr.find_all(["th", "td"]):
                count += 1
        return count

    return _count_rows(wikitables[0]), _count_rows(wikitables[1])


def fetch_wikipedia_holidays(
    session: requests.Session,
    cfg: dict[str, Any],
    logger: Any,
    refresh: bool = False,
) -> tuple[Path, int, int, int, bool]:
    """Ethically scrape Wikipedia Public Holidays in Egypt, failing closed on robots.txt."""
    root = get_project_root()
    wiki_cfg = cfg["sources"]["wikipedia"]
    cache_file = root / wiki_cfg["cache_file"]
    downloaded = False

    if refresh or not cache_file.exists():
        user_agent = _resolve_user_agent(cfg)
        session.headers.update({"User-Agent": user_agent})

        try:
            robots_resp = _request_with_retries(session, wiki_cfg["robots_url"], cfg, logger)
            rp = _validate_and_parse_robots(robots_resp)
        except Exception as exc:
            logger.error("Failed to retrieve or validate robots.txt (%s): %s", wiki_cfg["robots_url"], exc)
            raise RuntimeError(
                f"Aborting Wikipedia scrape: robots.txt check failed ({wiki_cfg['robots_url']}): {exc}"
            ) from exc

        if not rp.can_fetch(user_agent, wiki_cfg["url"]):
            logger.error("robots.txt disallows scraping %s for User-Agent %s", wiki_cfg["url"], user_agent)
            raise PermissionError(f"robots.txt disallows scraping {wiki_cfg['url']}")

        logger.info("robots.txt check passed for %s", wiki_cfg["url"])
        resp = _request_with_retries(session, wiki_cfg["url"], cfg, logger)
        cache_file.write_text(resp.text, encoding="utf-8")
        downloaded = True
        logger.info("Cached Wikipedia HTML snapshot: %s", cache_file.name)
    else:
        logger.info("Using cached Wikipedia HTML snapshot: %s", cache_file.name)

    fixed_rows, movable_rows = _count_wikipedia_table_records(cache_file.read_text(encoding="utf-8"))
    return cache_file, fixed_rows + movable_rows, fixed_rows, movable_rows, downloaded


def write_source_evaluation(cfg: dict[str, Any], logger: Any) -> None:
    """Generate reports/source_evaluation.md documenting reliability, readability, cleanliness, longevity."""
    root = get_project_root()
    report_path = root / cfg["paths"]["reports_dir"] / "source_evaluation.md"
    content = """# Source Evaluation Report

| Source | Format | Reliability | Readability | Cleanliness | Longevity | Known Defects & Mitigations |
|---|---|---|---|---|---|---|
| **GeoNames Egypt (`EG.txt`)** | Tab-separated text (`.zip`) | High (established geographic gazetteer) | Moderate (no header row; 19 fixed columns) | Moderate (Arabic names packed in `alternatenames`) | High (stable dump URLs) | Assign column names from `readme.txt`; parse Arabic tokens via Unicode range regex. |
| **AlAdhan Prayer Times & Hijri API** | REST JSON API | High (widely used Islamic calendar API) | High (structured JSON per day) | Moderate (times include `(EET)`/`(EEST)` suffix; tabular `HJCoSA` Hijri dates can differ by $\\pm 1$ day from official moon-sighting) | High (versioned `/v1/` endpoints) | Cache all 180 monthly responses locally; strip timezone suffix; document tabular Hijri limitation (no official moon-sighting comparison source in pipeline). |
| **Wikipedia: Public holidays in Egypt** | HTML page (scraped) | Moderate-High (community maintained, well-cited) | Moderate (2 separate tables: fixed vs. movable) | Low-Moderate (footnotes, date ranges, movable Hijri text) | Moderate (HTML structure can change) | Respect `robots.txt` + `User-Agent`; cache HTML once; resolve movable dates via Hijri calendar. |
"""
    report_path.write_text(content, encoding="utf-8")
    logger.info("Generated %s", report_path.relative_to(root))


def run_ingestion(sample_only: bool = False, refresh: bool = False) -> None:
    """Execute Stage 1 ingestion, write MANIFEST.csv, and generate source_evaluation.md."""
    cfg = load_config()
    ensure_directories(cfg)
    logger = setup_logger(cfg, "ingestion")
    root = get_project_root()
    manifest_path = root / cfg["paths"]["manifest_path"]
    existing_manifest = _load_existing_manifest(manifest_path)

    session = requests.Session()
    session.headers.update({"User-Agent": cfg["http"]["user_agent"]})

    zip_path, txt_path, geo_rows, zip_downloaded, txt_downloaded = fetch_geonames(
        session, cfg, logger, refresh=refresh
    )
    cities_df = select_top_cities(cfg, txt_path, logger)

    zip_rel = zip_path.relative_to(root).as_posix()
    txt_rel = txt_path.relative_to(root).as_posix()
    manifest_rows: list[dict[str, Any]] = [
        {
            "file": zip_rel,
            "source_url": cfg["sources"]["geonames"]["url"],
            "retrieved_at_utc": utc_now_iso()
            if zip_downloaded
            else _preserved_timestamp(zip_rel, zip_path, existing_manifest),
            "sha256": compute_sha256(zip_path),
            "rows": 0,
            "notes": "GeoNames EG.zip compressed raw archive (contains EG.txt)",
        },
        {
            "file": txt_rel,
            "source_url": cfg["sources"]["geonames"]["url"],
            "retrieved_at_utc": utc_now_iso()
            if txt_downloaded
            else _preserved_timestamp(txt_rel, txt_path, existing_manifest),
            "sha256": compute_sha256(txt_path),
            "rows": geo_rows,
            "notes": "GeoNames EG.txt raw snapshot (no header)",
        },
    ]

    aladhan_entries = fetch_aladhan_calendar(
        session,
        cities_df,
        cfg,
        logger,
        sample_only=sample_only,
        refresh=refresh,
        existing_manifest=existing_manifest,
    )
    manifest_rows.extend(aladhan_entries)

    wiki_path, wiki_rows, wiki_fixed, wiki_movable, wiki_downloaded = fetch_wikipedia_holidays(
        session, cfg, logger, refresh=refresh
    )
    wiki_rel = wiki_path.relative_to(root).as_posix()
    manifest_rows.append(
        {
            "file": wiki_rel,
            "source_url": cfg["sources"]["wikipedia"]["url"],
            "retrieved_at_utc": utc_now_iso()
            if wiki_downloaded
            else _preserved_timestamp(wiki_rel, wiki_path, existing_manifest),
            "sha256": compute_sha256(wiki_path),
            "rows": wiki_rows,
            "notes": (
                f"Wikipedia Public holidays in Egypt HTML snapshot "
                f"({wiki_fixed} fixed + {wiki_movable} movable source-table records)"
            ),
        }
    )

    pd.DataFrame(manifest_rows).to_csv(manifest_path, index=False)
    logger.info("Wrote %s with %d entries.", manifest_path.relative_to(root), len(manifest_rows))
    write_source_evaluation(cfg, logger)


if __name__ == "__main__":
    run_ingestion(sample_only=False)
