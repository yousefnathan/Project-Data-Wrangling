"""Automated unit tests for Project 25 feature engineering, text/regex normalization, DST, and fuzzy matching."""

from __future__ import annotations

import logging
import unittest
from datetime import timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from src.cleaning import (
    TZ_BRACKET_RE,
    _clean_text,
    _extract_arabic_name,
    _orthodox_easter_gregorian,
    score_fuzzy_match,
)
from src.profiling import _city_slug
from src.transformation import _log_dst_transitions, _to_utc_components


class TestTimePatternAndDST(unittest.TestCase):
    """Test prayer time regex stripping and Africa/Cairo -> UTC DST conversions."""

    def setUp(self) -> None:
        self.cairo_tz = ZoneInfo("Africa/Cairo")
        self.utc_tz = ZoneInfo("UTC")
        self.logger = logging.getLogger("test_pipeline_features")
        self.logger.addHandler(logging.NullHandler())

    def test_strip_tz_bracket_and_convert_eet_eest(self) -> None:
        raw_eet = "04:32 (EET)"
        raw_eest = "04:32 (EEST)"

        tz_eet = TZ_BRACKET_RE.search(raw_eet)
        tz_eest = TZ_BRACKET_RE.search(raw_eest)
        self.assertIsNotNone(tz_eet)
        self.assertIsNotNone(tz_eest)
        self.assertEqual(tz_eet.group(1), "EET")
        self.assertEqual(tz_eest.group(1), "EEST")

        clean_eet = TZ_BRACKET_RE.sub("", raw_eet).strip()
        clean_eest = TZ_BRACKET_RE.sub("", raw_eest).strip()
        self.assertEqual(clean_eet, "04:32")
        self.assertEqual(clean_eest, "04:32")

        # Winter (EET = UTC+2): 04:32 -> 02:32 UTC
        _, iso_eet, hhmm_eet = _to_utc_components(
            "2023-01-15", clean_eet, self.cairo_tz, self.utc_tz, self.logger, "Fajr", "Cairo"
        )
        self.assertEqual(hhmm_eet, "02:32")
        self.assertEqual(iso_eet, "2023-01-15T02:32:00Z")

        # Summer (EEST = UTC+3): 04:32 -> 01:32 UTC
        _, iso_eest, hhmm_eest = _to_utc_components(
            "2023-07-15", clean_eest, self.cairo_tz, self.utc_tz, self.logger, "Fajr", "Cairo"
        )
        self.assertEqual(hhmm_eest, "01:32")
        self.assertEqual(iso_eest, "2023-07-15T01:32:00Z")

    def test_africa_cairo_dst_transition_dates(self) -> None:
        all_dates = pd.Series(pd.date_range("2023-01-01", "2025-12-31", freq="D").strftime("%Y-%m-%d"))
        transitions = _log_dst_transitions(all_dates, self.cairo_tz, self.logger)

        expected = [
            ("2023-04-28", "+02:00", "+03:00"),
            ("2023-10-27", "+03:00", "+02:00"),
            ("2024-04-26", "+02:00", "+03:00"),
            ("2024-11-01", "+03:00", "+02:00"),
            ("2025-04-25", "+02:00", "+03:00"),
            ("2025-10-31", "+03:00", "+02:00"),
        ]
        self.assertEqual(transitions, expected)


class TestTextNormalizationAndHolidays(unittest.TestCase):
    """Test Arabic/city text normalization, footnote stripping, and holiday aggregation."""

    def test_arabic_name_extraction_and_city_slug(self) -> None:
        cairo_alt = "Al-Qahirah,Cairo,القاهرة,قاهرة,El Cairo"
        self.assertEqual(_extract_arabic_name(cairo_alt), "القاهرة")

        alex_alt = "Alexandria,Al-Iskandariyah,الإسكندرية,اسكندرية"
        self.assertEqual(_extract_arabic_name(alex_alt), "الإسكندرية")

        self.assertEqual(_extract_arabic_name(""), "")
        self.assertEqual(_city_slug("Shubra al Khaymah"), "shubra_al_khaymah")
        self.assertEqual(_city_slug("Port Said"), "port_said")

    def test_wikipedia_footnote_stripping_and_sham_el_nessim_dates(self) -> None:
        self.assertEqual(_clean_text("30 June Day[1][note 2]  "), "30 June Day")

        sham_2023 = (_orthodox_easter_gregorian(2023) + timedelta(days=1)).strftime("%Y-%m-%d")
        sham_2024 = (_orthodox_easter_gregorian(2024) + timedelta(days=1)).strftime("%Y-%m-%d")
        sham_2025 = (_orthodox_easter_gregorian(2025) + timedelta(days=1)).strftime("%Y-%m-%d")
        self.assertEqual((sham_2023, sham_2024, sham_2025), ("2023-04-17", "2024-05-06", "2025-04-21"))

    def test_overlapping_holiday_aggregation_no_row_duplication(self) -> None:
        calendar_df = pd.DataFrame(
            {
                "city_id": ["360630", "360630"],
                "gregorian_date": ["2023-06-30", "2023-07-01"],
            }
        )
        holidays_df = pd.DataFrame(
            {
                "holiday_date": ["2023-06-30", "2023-06-30", "2023-07-01"],
                "holiday_name": ["30 June Day", "Eid al-Adha (Day 3)", "Eid al-Adha (Day 4)"],
                "holiday_type": ["fixed", "movable_hijri", "movable_hijri"],
            }
        )

        holidays_agg = (
            holidays_df.groupby("holiday_date", as_index=False)
            .agg(
                holiday_name=("holiday_name", lambda s: "; ".join(dict.fromkeys(s.astype(str)))),
                holiday_type=("holiday_type", lambda s: "; ".join(dict.fromkeys(s.astype(str)))),
            )
        )
        merged = calendar_df.merge(
            holidays_agg,
            left_on="gregorian_date",
            right_on="holiday_date",
            how="left",
            validate="many_to_one",
        )

        self.assertEqual(len(merged), 2)
        june_30_row = merged.loc[merged["gregorian_date"] == "2023-06-30"].iloc[0]
        self.assertEqual(june_30_row["holiday_name"], "30 June Day; Eid al-Adha (Day 3)")
        self.assertEqual(june_30_row["holiday_type"], "fixed; movable_hijri")


class TestFuzzyMatchHelper(unittest.TestCase):
    """Test difflib.SequenceMatcher fuzzy matching and threshold classification."""

    def test_fuzzy_match_decisions(self) -> None:
        score_fitr, dec_fitr = score_fuzzy_match("Eid al-Fitr", "Eid-ul-Fitr", threshold=0.85)
        self.assertGreaterEqual(score_fitr, 0.85)
        self.assertEqual(dec_fitr, "match")

        score_rev, dec_rev = score_fuzzy_match(
            "Prophet Muhammad's Birthday", "Urs of Muhammad Bāqi Billāh  ق", threshold=0.85
        )
        self.assertGreaterEqual(score_rev, 0.55)
        self.assertLess(score_rev, 0.85)
        self.assertEqual(dec_rev, "review")

        score_rej, dec_rej = score_fuzzy_match("Sham El Nessim (Spring Festival)", "Eid-ul-Fitr", threshold=0.85)
        self.assertLess(score_rej, 0.55)
        self.assertEqual(dec_rej, "reject")

        # Raising threshold above 0.9091 demotes Eid al-Fitr vs Eid-ul-Fitr to review
        _, dec_strict = score_fuzzy_match("Eid al-Fitr", "Eid-ul-Fitr", threshold=0.95)
        self.assertEqual(dec_strict, "review")


if __name__ == "__main__":
    unittest.main()
