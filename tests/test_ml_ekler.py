"""Son ekler için kontroller: ml_classify (hedef, F1 eşiği, maç penceresi), ml_tune (aday ayarlar, iç bloklar),
model_vehicles (araç sayısı sonucu).

Çalıştırma (proje kökünden):  python -m unittest discover -s tests -v
Gerçek veri gerekmez; küçük, sonucu bilinen örnekler kullanılır.
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ml_classify import best_f1_threshold, make_target, window_mask  # noqa: E402
from ml_tune import DEFAULT, GRID, candidate_configs, inner_blocks  # noqa: E402
from model_vehicles import add_vehicle_outcome  # noqa: E402


class TestTarget(unittest.TestCase):
    def test_threshold_and_missing_reference(self):
        d = pd.DataFrame({"speed": [40, 33, 34.1, 20, 50],
                          "lag_4w_median": [40, 40, 40, np.nan, 0]})
        t = make_target(d, threshold=0.15)
        # Referansı eksik ya da 0 olan satırlar çıkar
        self.assertEqual(len(t), 3)
        # 40 * 0,85 = 34: 33 anormal, 34,1 normal, 40 normal
        self.assertEqual(t.y.tolist(), [0, 1, 0])


class TestF1Threshold(unittest.TestCase):
    def test_perfect_separation(self):
        y = np.array([0, 0, 0, 1, 1])
        p = np.array([0.1, 0.2, 0.3, 0.8, 0.9])
        thr = best_f1_threshold(y, p)
        self.assertTrue(0.3 < thr <= 0.8)
        self.assertTrue(((p >= thr).astype(int) == y).all())


class TestWindowMask(unittest.TestCase):
    def test_only_own_stadium_and_window(self):
        df = pd.DataFrame({"match_here": [1, 1, 1, 0, 1],
                           "own_stadium": [1, 0, 1, np.nan, 1],
                           "rel_hour": [2, 2, 5, np.nan, -3]})
        self.assertEqual(window_mask(df).tolist(), [True, False, False, False, True])


class TestTuneCandidates(unittest.TestCase):
    def test_first_is_default_and_all_unique_in_grid(self):
        c = candidate_configs(12)
        self.assertEqual(len(c), 12)
        self.assertEqual(c[0], DEFAULT)
        self.assertEqual(len({tuple(sorted(x.items())) for x in c}), 12)
        for cfg in c:
            for k, v in cfg.items():
                self.assertIn(v, GRID[k])
        # Aynı tohumla aynı adaylar (yeniden üretilebilirlik)
        self.assertEqual(c, candidate_configs(12))

    def test_inner_blocks_are_before_test_and_contiguous(self):
        t0 = pd.Timestamp("2023-01-01")
        (s1, e1), (s2, e2) = inner_blocks(t0)
        self.assertEqual(e2, t0)                       # son blok test başlangıcında biter
        self.assertEqual(e1, s2)                       # bloklar ardışık
        self.assertEqual(s1, pd.Timestamp("2022-05-01"))


class TestVehicleOutcome(unittest.TestCase):
    def test_log_with_floor(self):
        x = add_vehicle_outcome(pd.DataFrame({"n_vehicles": [0, 1, np.e ** 2]}))
        np.testing.assert_allclose(x.y_veh, [0.0, 0.0, 2.0])


if __name__ == "__main__":
    unittest.main()
