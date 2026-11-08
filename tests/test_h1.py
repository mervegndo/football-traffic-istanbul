import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from analyze_h1 import bootstrap_medians, correct_tests, shift_fixtures, signed_rank
from build_dataset import build_effects, event_hours
from control_days import select_controls


class H1Checks(unittest.TestCase):
    def test_direction_zeros_and_missing(self):
        self.assertLess(signed_rank(-np.arange(1, 21), "less")[1], .001)
        self.assertGreater(signed_rank(np.arange(1, 21), "less")[1], .99)
        self.assertEqual(signed_rank(np.zeros(20), "less")[1], 1)
        with self.assertRaises(ValueError):
            signed_rank([1, np.nan, 2], "less")

    def test_holm_families_and_bootstrap(self):
        table = pd.DataFrame({"metric": ["diff_kmh"] * 3 + ["diff_pct"] * 3,
                              "p_raw": [.01, .04, .03, .01, .04, .03]})
        result = correct_tests(table)
        np.testing.assert_allclose(result.p_holm_metric[:3], [.03, .06, .06])
        self.assertTrue((result.p_holm_all_metrics >= result.p_holm_metric).all())
        matrix = np.tile([-2., 5.], (8, 1))
        for clusters in (None, np.repeat([0, 1], 4)):
            ci = bootstrap_medians(matrix, 100, np.random.default_rng(8), clusters)
            np.testing.assert_allclose(ci, [[-2, 5], [-2, 5]])

    def test_cell_medians_before_aggregation_and_three_controls(self):
        kickoff = pd.Timestamp("2024-01-15 20:45")
        dates = pd.to_datetime(["2024-01-08 20:00", "2024-01-22 20:00", "2024-01-29 20:00"])
        rows = []
        for gh, ring, actual, values in (("a", 0, 30, [10, 20, 100]),
                                         ("b", 1, 80, [100, 100, 10]),
                                         ("c", 1, 199, [1, 2])):
            rows.append({"stadium_id": "FB", "geohash": gh, "ring": ring,
                         "datetime_local": kickoff.floor("h"), "avg_speed": actual})
            rows.extend({"stadium_id": "FB", "geohash": gh, "ring": ring,
                         "datetime_local": t, "avg_speed": v} for t, v in zip(dates, values))
        tc = pd.DataFrame(rows)
        panel = pd.DataFrame({"stadium_id": ["FB"] * 3, "geohash": ["a", "b", "c"],
                              "ring": [0, 1, 1], "in_panel": True})
        matches = pd.DataFrame({"match_id": ["m"], "stadium_id": ["FB"], "kickoff_local": [kickoff],
                                "date": [kickoff.normalize()], "season": ["2023-24"], "is_derby": [0],
                                "fans_allowed": [1], "overlap_same_day": [0]})
        cd = pd.DataFrame({"match_id": ["m"] * 3, "control_date": dates.strftime("%Y-%m-%d"),
                           "week_offset": [-1, 1, 2]})
        _, effects, _ = build_effects(tc, panel, matches, cd)
        r = effects[effects.ring_group == "r01"].iloc[0]
        self.assertEqual((r.n_cell_hours, r.match_speed, r.baseline, r.diff_kmh), (2, 55, 60, -5))

    def test_placebo_moves_date_and_preserves_real_blackouts(self):
        kickoff = pd.Timestamp("2023-10-22 16:45")
        matches = pd.DataFrame({"match_id": ["m"], "stadium_id": ["FB"], "kickoff_local": [kickoff],
                                "date": [kickoff.normalize()], "overlap_same_day": [0]})
        pseudo = shift_fixtures(matches, -24)
        ev = event_hours(pseudo, None)
        center = ev.loc[ev.rel_hour == 0, "datetime_local"].iloc[0]
        self.assertEqual(center, pd.Timestamp("2023-10-21 16:00"))
        hours = pd.date_range("2023-09-01", "2023-11-30 23:00", freq="h")
        sh = pd.DataFrame({"datetime_local": hours, "stadium_id": "FB", "n_cells_present": 1, "n_panel_cells": 1})
        calendar = pd.DataFrame({"date": pd.date_range("2023-09-01", "2023-11-30").strftime("%Y-%m-%d"),
                                 "is_public_holiday": 0, "is_arife": 0})
        cd, _, candidates = select_controls(pseudo, sh, calendar, [], blackout_dates={pd.Timestamp("2023-10-14").date()})
        self.assertNotIn("2023-10-14", {r["control_date"] for r in cd})
        self.assertEqual(next(r for r in candidates if r["control_date"] == "2023-10-14")["rejection_reason"], "stadium_match_day")
        self.assertTrue(all(pd.Timestamp(r["control_date"]).weekday() == 5 for r in cd))


if __name__ == "__main__":
    unittest.main()
