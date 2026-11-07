"""Small regression checks for Emre's collection and matching rules."""

import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from build_dataset import window_hours
from collect_calendar import build_calendar, build_curfews, general_intervals
from collect_fixtures import mark_same_day_overlap, parse_row_text, stadium_id
from collect_weather import HOURLY, get_hourly
from control_days import select_controls


class CollectionChecks(unittest.TestCase):
    def test_tff_turkish_names_and_overlap(self):
        self.assertEqual(stadium_id("KASIMPAŞA A.Ş."), "KAS")
        self.assertEqual(parse_row_text("01.01.2024 20:45 BEŞİKTAŞ A.Ş. 2 - 1 KASIMPAŞA A.Ş.")["home_goals"], 2)
        rows = [{"stadium_id": sid, "kickoff_local": day + " 20:00:00"}
                for sid, day in (("BJK", "2024-01-01"), ("KAS", "2024-01-01"),
                                 ("FB", "2024-01-01"), ("BJK", "2024-01-02"))]
        self.assertEqual(mark_same_day_overlap(rows), {"2024-01-01"})
        self.assertEqual([r["overlap_same_day"] for r in rows], [1, 1, 0, 0])

    def test_weather_requires_istanbul(self):
        session = Mock()
        session.get.return_value.status_code = 200
        payload = {"timezone": "Europe/Istanbul", "utc_offset_seconds": 10800,
                   "hourly": {"time": ["2024-01-01T00:00"], **{key: [0] for key in HOURLY}}}
        session.get.return_value.json.return_value = payload
        rows = get_hourly(session, "FB", 40.98, 29.03, "2024-01-01", "2024-01-01")
        self.assertEqual(rows[0]["datetime_local"], "2024-01-01 00:00:00")
        self.assertEqual(session.get.call_args.kwargs["params"]["timezone"], "Europe/Istanbul")
        payload["timezone"] = "GMT"
        payload["utc_offset_seconds"] = 0
        with self.assertRaises(RuntimeError):
            get_hourly(session, "FB", 40.98, 29.03, "2024-01-01", "2024-01-01")

    def test_holidays_and_curfew_policy_boundaries(self):
        curfews = build_curfews()
        intervals = general_intervals(curfews)
        self.assertTrue(all(left < right for left, right in intervals))
        self.assertTrue(all(a[1] < b[0] for a, b in zip(intervals, intervals[1:])))
        calendar = {r["date"]: r for r in build_calendar(date(2020, 8, 1), date(2025, 1, 31), curfews)}
        for day, expected in {"2020-11-20": 0, "2020-11-21": 4, "2020-11-22": 14,
                              "2021-01-01": 24, "2021-03-06": 8, "2021-03-07": 24,
                              "2021-04-03": 24, "2021-04-23": 24, "2021-05-01": 24,
                              "2021-05-17": 8, "2021-05-19": 8, "2021-06-05": 7,
                              "2021-06-06": 24, "2021-07-01": 5, "2021-07-02": 0}.items():
            self.assertEqual(calendar[day]["curfew_hours"], expected, day)
        self.assertTrue(all(0 <= r["curfew_hours"] <= 24 for r in calendar.values()))
        self.assertEqual(calendar["2021-05-12"]["is_arife"], 1)
        self.assertEqual(calendar["2022-05-01"]["is_arife"], 1)
        self.assertEqual(calendar["2021-10-28"]["is_public_holiday"], 1)
        self.assertEqual(calendar["2021-10-28"]["is_arife"], 0)


class ControlChecks(unittest.TestCase):
    def setUp(self):
        hours = pd.date_range("2023-09-01", "2023-11-30 23:00", freq="h")
        self.sh = pd.concat([pd.DataFrame({"datetime_local": hours, "stadium_id": sid,
                                          "n_cells_present": 1, "n_panel_cells": 1})
                             for sid in ("FB", "GS")], ignore_index=True)
        missing = (self.sh.stadium_id == "FB") & self.sh.datetime_local.isin(
            pd.date_range("2023-11-05 17:00", periods=7, freq="h"))
        self.sh.loc[missing, "n_cells_present"] = 0
        self.matches = pd.DataFrame({"match_id": ["1", "2"], "stadium_id": ["FB", "GS"],
                                     "kickoff_local": pd.to_datetime(["2023-10-22 20:45", "2023-10-15 20:00"]),
                                     "overlap_same_day": [0, 0]})
        self.calendar = pd.DataFrame({"date": pd.date_range("2023-09-01", "2023-11-30").strftime("%Y-%m-%d"),
                                     "is_public_holiday": 0, "is_arife": 0})
        self.calendar.loc[self.calendar.date == "2023-10-29", "is_public_holiday"] = 1
        self.curfews = [{"start_local": "2023-11-12 21:00:00", "end_local": "2023-11-13 05:00:00",
                         "scope": "genel", "source": "https://example.gov.tr/unit-test-fixture"}]

    def test_candidate_filters_and_same_weekday(self):
        controls, audit, candidates = select_controls(self.matches, self.sh, self.calendar, self.curfews)
        selected = [r for r in controls if r["match_id"] == "1"]
        self.assertEqual({r["control_date"] for r in selected},
                         {"2023-09-24", "2023-10-01", "2023-10-08", "2023-11-19"})
        rejected = {r["control_date"]: r["rejection_reason"] for r in candidates if r["match_id"] == "1"}
        self.assertEqual(rejected["2023-10-15"], "stadium_match_day")
        self.assertEqual(rejected["2023-10-29"], "holiday_or_arife")
        self.assertEqual(rejected["2023-11-05"], "window_coverage")
        self.assertEqual(rejected["2023-11-12"], "curfew_mismatch")
        self.assertEqual(next(r for r in audit if r["match_id"] == "1")["eligible_h1"], 1)

    def test_three_controls_required_and_overlap_kept_for_sensitivity(self):
        self.matches.loc[0, "overlap_same_day"] = 1
        _, audit, _ = select_controls(self.matches, self.sh, self.calendar, self.curfews)
        row = next(r for r in audit if r["match_id"] == "1")
        self.assertEqual((row["retained"], row["eligible_h1"]), (1, 0))
        self.calendar.loc[self.calendar.date.isin(["2023-09-24", "2023-10-01"]), "is_public_holiday"] = 1
        controls, audit, _ = select_controls(self.matches, self.sh, self.calendar, self.curfews)
        self.assertFalse(any(r["match_id"] == "1" for r in controls))
        self.assertIn("fewer_than_3_controls", next(r for r in audit if r["match_id"] == "1")["exclusion_reason"])

    def test_missing_match_window_and_midnight(self):
        expected = pd.Timestamp("2023-10-23 00:00")
        self.assertEqual(window_hours(pd.Timestamp("2023-10-22 21:45"))[-1], expected)
        affected = (self.sh.stadium_id == "FB") & self.sh.datetime_local.isin(window_hours(self.matches.loc[0, "kickoff_local"]))
        self.sh.loc[affected, "n_cells_present"] = 0
        _, audit, _ = select_controls(self.matches, self.sh, self.calendar, self.curfews)
        self.assertIn("match_window_coverage", next(r for r in audit if r["match_id"] == "1")["exclusion_reason"])


if __name__ == "__main__":
    unittest.main()
