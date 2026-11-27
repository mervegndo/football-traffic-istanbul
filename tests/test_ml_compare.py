"""ml_compare.py kontrolleri: Ridge tasarım matrisi, eğitimden ölçekleme, Holm, maç etkisini geri bulma.

Çalıştırma (proje kökünden):  python -m unittest discover -s tests -v
Gerçek veri gerekmez; küçük, sonucu bilinen yapay örnekler kullanılır.
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ml_compare import fit_ridge, fit_scaling, holm, ridge_design, tree_matrix  # noqa: E402
from ml_predict import BASE_FEATURES, MATCH_FEATURES  # noqa: E402


def toy_table(n_days=120, seed=0, effect=-10.0):
    """2 stadyum, saatlik. Stadyum 0'da her 14 günde bir 19:00 maçı; +2 ve +3 saatte hız `effect` km/s değişir."""
    rng = np.random.default_rng(seed)
    t = pd.date_range("2022-01-01", periods=24 * n_days, freq="h")
    out = []
    for s in (0, 1):
        d = pd.DataFrame({"datetime_local": t, "stadium": s, "stadium_id": ["FB", "BJK"][s]})
        d["hour"], d["dow"], d["month"] = t.hour, t.day_of_week, t.month
        d["is_weekend"] = (d.dow >= 5).astype(int)
        d["t_years"] = np.arange(len(d)) / (24 * 365.25)
        for c in ["holiday", "arife", "school_holiday", "ramadan", "iftar", "pre_iftar", "curfew", "snow",
                  "other_event_here"]:
            d[c] = 0
        d["temp_c"], d["precip_mm"], d["wind_kmh"] = 15.0, 0.0, 10.0
        speed = 40 + 5 * s - 8 * np.exp(-((d.hour - 18) ** 2) / 4) + rng.normal(0, 0.5, len(d))
        rel = np.full(len(d), np.nan)
        if s == 0:
            kick = t[(t.hour == 19) & (np.arange(len(t)) // 24 % 14 == 3)]
            pos = {ts: i for i, ts in enumerate(t)}
            for k in kick:
                for r in range(-6, 7):
                    i = pos.get(k + pd.Timedelta(hours=r))
                    if i is not None:
                        rel[i] = r
        speed = np.where(np.isin(rel, [2, 3]), speed + effect, speed)
        d["speed"] = speed
        d["lag24"] = pd.Series(speed).shift(24).to_numpy()
        d["lag168"] = pd.Series(speed).shift(168).to_numpy()
        d["lag_4w_median"] = d["lag168"]
        d["rel_hour"] = rel
        d["match_here"] = (~np.isnan(rel)).astype(int)
        d["is_derby"] = np.where(d.match_here == 1, 0, -1)
        d["fans"] = np.where(d.match_here == 1, 1, -1)
        d["kickoff_hour"] = np.where(d.match_here == 1, 19, -1)
        out.append(d)
    return pd.concat(out, ignore_index=True)


class TestRidgeDesign(unittest.TestCase):
    def setUp(self):
        self.d = toy_table(n_days=60)
        self.sc = fit_scaling(self.d)

    def test_shapes_and_no_missing(self):
        xb = ridge_design(self.d, self.sc, with_match=False)
        xm = ridge_design(self.d, self.sc, with_match=True)
        # 7 sayısal + 3 eksik bayrağı + 9 ikili + 5 stadyum x (24 saat + 7 gün) + 12 ay = 186
        self.assertEqual(xb.shape[1], 186)
        # + 13 göreli saat x (5 stadyum + seyirci + derbi) + diğer etkinlik = 186 + 91 + 1
        self.assertEqual(xm.shape[1], 278)
        self.assertFalse(np.isnan(xb).any())
        self.assertFalse(np.isnan(xm).any())

    def test_match_columns_zero_without_match(self):
        xm = ridge_design(self.d, self.sc, with_match=True)
        no_match = (self.d.match_here == 0).to_numpy()
        # Maç sütunları (son 92, 'diğer etkinlik' dahil; burada etkinlik hep 0) maçsız saatlerde 0 olmalı
        self.assertEqual(np.abs(xm[no_match, 186:]).sum(), 0)
        # Her maç saatinde tam bir 'stadyum x göreli saat' sütunu 1
        match_rows = xm[~no_match, 186:277]
        st_cols = [k * 7 + s for k in range(13) for s in range(5)]
        np.testing.assert_array_equal(match_rows[:, st_cols].sum(axis=1), 1)

    def test_scaling_uses_training_values_only(self):
        train = self.d.iloc[:1000]
        sc = fit_scaling(train)
        test = self.d.iloc[[2000]].copy()
        test["lag24"] = np.nan
        x = ridge_design(test, sc, with_match=False)
        # Eksik lag24, EĞİTİM medyanıyla doldurulur -> ölçeklenmiş değer (median - mean) / sd
        expected = (sc["median"]["lag24"] - sc["mean"]["lag24"]) / sc["sd"]["lag24"]
        self.assertAlmostEqual(x[0, 4], expected, places=10)
        self.assertEqual(x[0, 7], 1.0)   # lag24 eksik bayrağı


class TestTreeMatrix(unittest.TestCase):
    def test_missing_values_are_marked(self):
        d = toy_table(n_days=10)
        x = tree_matrix(d, BASE_FEATURES + MATCH_FEATURES)
        self.assertFalse(np.isnan(x).any())


class TestHolm(unittest.TestCase):
    def test_against_statsmodels(self):
        from statsmodels.stats.multitest import multipletests
        p = [0.01, 0.04, 0.03, 0.2]
        np.testing.assert_allclose(holm(p), multipletests(p, method="holm")[1])


class TestRidgeRecoversMatchEffect(unittest.TestCase):
    def test_match_features_reduce_error_on_match_hours(self):
        d = toy_table(n_days=150, effect=-10.0)
        d = d[d.lag168.notna()].reset_index(drop=True)
        cut = d.datetime_local.quantile(0.75)
        train, test = d[d.datetime_local < cut], d[d.datetime_local >= cut]
        post = (test.match_here == 1) & test.rel_hour.isin([2, 3])
        err = {}
        for with_match in (False, True):
            mdl, sc, _, _ = fit_ridge(train, with_match)
            pred = mdl.predict(ridge_design(test, sc, with_match))
            err[with_match] = np.mean(np.abs(pred - test.speed.to_numpy())[post.to_numpy()])
        # Maç bilgisi olmayan model 10 km/s'lik düşüşü göremez; maç bilgisi olan neredeyse tamamen yakalar
        self.assertGreater(err[False], 5)
        self.assertLess(err[True], 1.5)


if __name__ == "__main__":
    unittest.main()
