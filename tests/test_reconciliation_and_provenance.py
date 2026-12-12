"""Acceptance tests for GeoNames reconciliation, fail-closed robots.txt, and provenance/refresh."""

from __future__ import annotations

import logging
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import requests

from src.ingestion import (
    _resolve_user_agent,
    fetch_wikipedia_holidays,
    run_ingestion,
)
from src.utils import compute_sha256, load_config, verify_manifest
from src.validation import check_geonames_reconciliation


class TestGeoNamesReconciliation(unittest.TestCase):
    """Acceptance tests for Task 1: GeoNames source-level row reconciliation."""

    def test_snapshot_reconciliation_counts_and_reasons(self) -> None:
        cfg = load_config()
        root = Path(__file__).resolve().parent.parent
        cities_df = pd.read_csv(root / cfg["paths"]["interim_dir"] / "cities_clean.csv")
        excl_df = pd.read_csv(root / cfg["paths"]["interim_dir"] / "geonames_scope_excluded.csv")
        rej_df = pd.read_csv(root / cfg["paths"]["rejected_dir"] / "geonames_rejected.csv")
        manifest_df = pd.read_csv(root / cfg["paths"]["manifest_path"])

        raw_geo_rows = int(
            manifest_df.loc[manifest_df["file"] == "data/raw/geonames_EG.txt", "rows"].iloc[0]
        )
        self.assertEqual(raw_geo_rows, 35030)
        self.assertEqual(len(cities_df), 5)
        self.assertEqual(len(excl_df), 35025)
        self.assertEqual(len(rej_df), 0)
        self.assertTrue((excl_df["exclusion_reason"].astype(str).str.strip() != "").all())

        gate = check_geonames_reconciliation(raw_geo_rows, len(cities_df), len(excl_df), len(rej_df))
        self.assertTrue(gate["passed"])
        self.assertEqual(gate["failing_rows"], 0)

    def test_reconciliation_gate_fails_when_record_missing(self) -> None:
        gate = check_geonames_reconciliation(
            raw_rows=35030,
            selected_rows=5,
            scope_excluded_rows=35024,
            rejected_rows=0,
        )
        self.assertFalse(gate["passed"])
        self.assertEqual(gate["failing_rows"], 1)


class TestWikipediaRobotsFailClosed(unittest.TestCase):
    """Acceptance tests for Task 2: fail-closed robots.txt and User-Agent contact email."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.logger = logging.getLogger("test_robots")
        self.logger.addHandler(logging.NullHandler())
        self.sample_html = (
            "<html><body>"
            "<table class='wikitable'><tr><th>Date</th><th>Name</th></tr><tr><td>Jan 7</td><td>Christmas</td></tr></table>"
            "<table class='wikitable'><tr><th>Date</th><th>Name</th></tr><tr><td>1 Shawwal</td><td>Eid</td></tr></table>"
            "</body></html>"
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make_cfg(self, contact_email: str = "team25@university.edu") -> dict:
        return {
            "sources": {
                "wikipedia": {
                    "url": "https://en.wikipedia.org/wiki/Public_holidays_in_Egypt",
                    "robots_url": "https://en.wikipedia.org/robots.txt",
                    "cache_file": "wikipedia_holidays.html",
                }
            },
            "http": {
                "user_agent": "HNU-DataWrangling-Team25/1.0",
                "contact_email": contact_email,
                "timeout_seconds": 5,
                "max_retries": 1,
                "backoff_seconds": 0.0,
                "request_delay_seconds": 0.0,
            },
        }

    def test_allowed_url_fetches_and_caches(self) -> None:
        cfg = self._make_cfg()
        session = MagicMock(spec=requests.Session)
        session.headers = {}

        robots_resp = MagicMock()
        robots_resp.status_code = 200
        robots_resp.headers = {"Content-Type": "text/plain; charset=utf-8"}
        robots_resp.text = "User-agent: *\nAllow: /\n"
        robots_resp.raise_for_status.return_value = None

        page_resp = MagicMock()
        page_resp.text = self.sample_html
        page_resp.raise_for_status.return_value = None

        session.get.side_effect = [robots_resp, page_resp]

        with patch("src.ingestion.get_project_root", return_value=self.tmp):
            path, total, fixed, movable, downloaded = fetch_wikipedia_holidays(session, cfg, self.logger)

        self.assertTrue(downloaded)
        self.assertTrue(path.exists())
        self.assertEqual((total, fixed, movable), (2, 1, 1))
        self.assertEqual(session.get.call_count, 2)

    def test_disallowed_url_raises_permission_error_without_target_request(self) -> None:
        cfg = self._make_cfg()
        session = MagicMock(spec=requests.Session)
        session.headers = {}

        robots_resp = MagicMock()
        robots_resp.status_code = 200
        robots_resp.headers = {"Content-Type": "text/plain"}
        robots_resp.text = "User-agent: *\nDisallow: /wiki/\n"
        robots_resp.raise_for_status.return_value = None
        session.get.return_value = robots_resp

        with patch("src.ingestion.get_project_root", return_value=self.tmp):
            with self.assertRaises(PermissionError):
                fetch_wikipedia_holidays(session, cfg, self.logger)

        self.assertEqual(session.get.call_count, 1)
        self.assertEqual(session.get.call_args[0][0], cfg["sources"]["wikipedia"]["robots_url"])

    def test_failed_robots_request_aborts_without_target_request(self) -> None:
        cfg = self._make_cfg()
        session = MagicMock(spec=requests.Session)
        session.headers = {}
        session.get.side_effect = requests.ConnectionError("network unreachable")

        with patch("src.ingestion.get_project_root", return_value=self.tmp):
            with self.assertRaises(RuntimeError):
                fetch_wikipedia_holidays(session, cfg, self.logger)

        self.assertEqual(session.get.call_count, 1)

    def test_existing_cache_skips_http_requests(self) -> None:
        cfg = self._make_cfg(contact_email="")
        (self.tmp / "wikipedia_holidays.html").write_text(self.sample_html, encoding="utf-8")
        session = MagicMock(spec=requests.Session)
        session.headers = {}

        with patch("src.ingestion.get_project_root", return_value=self.tmp):
            path, total, fixed, movable, downloaded = fetch_wikipedia_holidays(
                session, cfg, self.logger, refresh=False
            )

        self.assertFalse(downloaded)
        self.assertEqual((total, fixed, movable), (2, 1, 1))
        session.get.assert_not_called()

    def test_example_email_rejected(self) -> None:
        cfg = self._make_cfg(contact_email="team25.dw@example.edu")
        with self.assertRaises(ValueError):
            _resolve_user_agent(cfg)

    def test_missing_email_aborts_without_http_requests(self) -> None:
        cfg = self._make_cfg(contact_email="")
        session = MagicMock(spec=requests.Session)
        session.headers = {}
        with patch("src.ingestion.get_project_root", return_value=self.tmp):
            with self.assertRaises(ValueError):
                fetch_wikipedia_holidays(session, cfg, self.logger)
        session.get.assert_not_called()

    def test_http_error_statuses_403_404_500_abort_without_target_request(self) -> None:
        cfg = self._make_cfg()
        for code in (403, 404, 500):
            with self.subTest(status_code=code):
                session = MagicMock(spec=requests.Session)
                session.headers = {}
                robots_resp = MagicMock()
                robots_resp.status_code = code
                robots_resp.headers = {"Content-Type": "text/plain"}
                robots_resp.raise_for_status.side_effect = requests.HTTPError(f"HTTP {code}")
                session.get.return_value = robots_resp

                with patch("src.ingestion.get_project_root", return_value=self.tmp):
                    with self.assertRaises(RuntimeError):
                        fetch_wikipedia_holidays(session, cfg, self.logger)

                self.assertEqual(session.get.call_count, 1)
                self.assertEqual(session.get.call_args[0][0], cfg["sources"]["wikipedia"]["robots_url"])

    def test_html_and_garbage_and_empty_robots_abort_without_target_request(self) -> None:
        cfg = self._make_cfg()
        bad_cases = [
            ("text/html", "<html><body><h1>Blocked</h1></body></html>"),
            ("text/plain", "<!DOCTYPE html><html><body>Login required</body></html>"),
            ("text/plain", "this is arbitrary garbage without directives"),
            ("text/plain", "   \n# only comments\n  "),
            ("text/plain", ""),
        ]
        for ctype, body in bad_cases:
            with self.subTest(ctype=ctype, body=body[:30]):
                session = MagicMock(spec=requests.Session)
                session.headers = {}
                robots_resp = MagicMock()
                robots_resp.status_code = 200
                robots_resp.headers = {"Content-Type": ctype}
                robots_resp.text = body
                robots_resp.raise_for_status.return_value = None
                session.get.return_value = robots_resp

                with patch("src.ingestion.get_project_root", return_value=self.tmp):
                    with self.assertRaises(RuntimeError):
                        fetch_wikipedia_holidays(session, cfg, self.logger)

                self.assertEqual(session.get.call_count, 1)
                self.assertEqual(session.get.call_args[0][0], cfg["sources"]["wikipedia"]["robots_url"])

    def test_valid_robots_with_comments_blank_lines_and_directives(self) -> None:
        cfg = self._make_cfg()
        session = MagicMock(spec=requests.Session)
        session.headers = {}

        robots_resp = MagicMock()
        robots_resp.status_code = 200
        robots_resp.headers = {"Content-Type": "text/plain"}
        robots_resp.text = (
            "# Wikipedia robots.txt excerpt\n"
            "\n"
            "Sitemap: https://en.wikipedia.org/sitemap.xml\n"
            "\n"
            "User-agent: *\n"
            "Crawl-delay: 1\n"
            "Disallow: /w/\n"
            "Allow: /wiki/Public_holidays_in_Egypt\n"
        )
        robots_resp.raise_for_status.return_value = None

        page_resp = MagicMock()
        page_resp.text = self.sample_html
        page_resp.raise_for_status.return_value = None
        session.get.side_effect = [robots_resp, page_resp]

        with patch("src.ingestion.get_project_root", return_value=self.tmp):
            path, total, fixed, movable, downloaded = fetch_wikipedia_holidays(session, cfg, self.logger)

        self.assertTrue(downloaded)
        self.assertTrue(path.exists())
        self.assertEqual((total, fixed, movable), (2, 1, 1))
        self.assertEqual(session.get.call_count, 2)


class TestProvenanceAndRefresh(unittest.TestCase):
    """Acceptance tests for Task 3: timestamp preservation, refresh, and SHA-256 verification."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        for d in [
            "data/raw/aladhan_cache",
            "data/interim",
            "data/rejected",
            "data/final",
            "reports/figures",
            "logs",
        ]:
            (self.tmp / d).mkdir(parents=True, exist_ok=True)

        # Build minimal GeoNames zip + txt
        txt_line = "\t".join(
            ["360630", "Cairo", "Cairo", "القاهرة", "30.06", "31.25", "P", "PPLC", "EG", "", "", "", "", "", "9606916", "", "", "Africa/Cairo", "2024-01-01"]
        ) + "\n"
        txt_path = self.tmp / "data/raw/geonames_EG.txt"
        txt_path.write_text(txt_line, encoding="utf-8")
        zip_path = self.tmp / "data/raw/geonames_EG.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("EG.txt", txt_line)

        # Minimal AlAdhan cache
        (self.tmp / "data/raw/aladhan_cache/cairo_2023_01.json").write_text(
            '{"data": [{"timings": {"Fajr": "05:18 (EET)"}, "date": {"gregorian": {"date": "01-01-2023"}, "hijri": {"date": "08-06-1444", "day": "8", "month": {"number": 6, "en": "Jumada al-Akhirah"}, "year": "1444"}}}]}',
            encoding="utf-8",
        )

        # Minimal Wikipedia HTML
        (self.tmp / "data/raw/wikipedia_holidays.html").write_text(
            "<html><body>"
            "<table class='wikitable'><tr><th>D</th><th>N</th></tr><tr><td>Jan 7</td><td>Christmas</td></tr></table>"
            "<table class='wikitable'><tr><th>D</th><th>N</th></tr><tr><td>1 Shawwal</td><td>Eid</td></tr></table>"
            "</body></html>",
            encoding="utf-8",
        )

        self.cfg = {
            "scope": {"country_code": "EG", "top_n_cities": 1, "years": [2023]},
            "paths": {
                "raw_dir": "data/raw",
                "interim_dir": "data/interim",
                "rejected_dir": "data/rejected",
                "final_dir": "data/final",
                "manifest_path": "data/raw/MANIFEST.csv",
                "reports_dir": "reports",
                "figures_dir": "reports/figures",
                "log_file": "logs/pipeline.log",
            },
            "sources": {
                "geonames": {
                    "url": "https://download.geonames.org/export/dump/EG.zip",
                    "zip_filename": "geonames_EG.zip",
                    "txt_filename": "geonames_EG.txt",
                    "columns": load_config()["sources"]["geonames"]["columns"],
                },
                "aladhan": {
                    "calendar_url_template": "https://api.aladhan.com/v1/calendar/{year}/{month}",
                    "method": 5,
                    "cache_dir": "data/raw/aladhan_cache",
                },
                "wikipedia": {
                    "url": "https://en.wikipedia.org/wiki/Public_holidays_in_Egypt",
                    "robots_url": "https://en.wikipedia.org/robots.txt",
                    "cache_file": "data/raw/wikipedia_holidays.html",
                },
            },
            "http": {
                "user_agent": "HNU-DataWrangling-Team25/1.0",
                "contact_email": "team25@university.edu",
                "timeout_seconds": 5,
                "max_retries": 1,
                "backoff_seconds": 0.0,
                "request_delay_seconds": 0.0,
            },
        }

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_cached_ingestion_preserves_timestamps_and_hash_failure_detected(self) -> None:
        logger = logging.getLogger("test_prov")
        logger.addHandler(logging.NullHandler())

        with (
            patch("src.ingestion.get_project_root", return_value=self.tmp),
            patch("src.utils.get_project_root", return_value=self.tmp),
            patch("src.ingestion.load_config", return_value=self.cfg),
            patch("src.ingestion.utc_now_iso", return_value="2026-01-01T00:00:00Z"),
        ):
            run_ingestion(sample_only=True, refresh=False)

        manifest_1 = pd.read_csv(self.tmp / "data/raw/MANIFEST.csv")
        self.assertEqual(len(manifest_1), 4)  # zip, txt, 1 aladhan json, wikipedia html
        self.assertIn("data/raw/geonames_EG.zip", set(manifest_1["file"]))
        wiki_rows = int(manifest_1.loc[manifest_1["file"] == "data/raw/wikipedia_holidays.html", "rows"].iloc[0])
        self.assertEqual(wiki_rows, 2)

        # Second run with later clock must preserve existing timestamps
        with (
            patch("src.ingestion.get_project_root", return_value=self.tmp),
            patch("src.utils.get_project_root", return_value=self.tmp),
            patch("src.ingestion.load_config", return_value=self.cfg),
            patch("src.ingestion.utc_now_iso", return_value="2026-12-31T23:59:59Z"),
        ):
            run_ingestion(sample_only=True, refresh=False)

        manifest_2 = pd.read_csv(self.tmp / "data/raw/MANIFEST.csv")
        self.assertListEqual(
            manifest_1["retrieved_at_utc"].tolist(),
            manifest_2["retrieved_at_utc"].tolist(),
        )

        # Explicit refresh updates timestamps for downloaded files
        new_zip_bytes = (self.tmp / "data/raw/geonames_EG.zip").read_bytes()
        aladhan_text = (self.tmp / "data/raw/aladhan_cache/cairo_2023_01.json").read_text(encoding="utf-8")
        wiki_text = (self.tmp / "data/raw/wikipedia_holidays.html").read_text(encoding="utf-8")

        def _mock_get(url: str, **kwargs):
            resp = MagicMock()
            resp.raise_for_status.return_value = None
            if "EG.zip" in url:
                resp.content = new_zip_bytes
            elif "aladhan.com" in url:
                resp.text = aladhan_text
            elif "robots.txt" in url:
                resp.text = "User-agent: *\nAllow: /\n"
            else:
                resp.text = wiki_text
            return resp

        with (
            patch("src.ingestion.get_project_root", return_value=self.tmp),
            patch("src.utils.get_project_root", return_value=self.tmp),
            patch("src.ingestion.load_config", return_value=self.cfg),
            patch("src.ingestion.utc_now_iso", return_value="2026-12-31T23:59:59Z"),
            patch("src.ingestion.requests.Session.get", side_effect=_mock_get),
        ):
            run_ingestion(sample_only=True, refresh=True)

        manifest_refreshed = pd.read_csv(self.tmp / "data/raw/MANIFEST.csv")
        self.assertTrue((manifest_refreshed["retrieved_at_utc"] == "2026-12-31T23:59:59Z").all())

        # Modifying a raw file causes verify_manifest to fail
        (self.tmp / "data/raw/wikipedia_holidays.html").write_text("tampered", encoding="utf-8")
        with patch("src.utils.get_project_root", return_value=self.tmp):
            with self.assertRaises(ValueError):
                verify_manifest(self.cfg, logger)


if __name__ == "__main__":
    unittest.main()
