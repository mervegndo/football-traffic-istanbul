"""Veri bilimi ekleri için kontroller: yöntem karşılaştırması (model_triangulation), maç profili kümeleme
(ml_cluster), conformal tahmin aralıkları (ml_conformal) ve güç analizi (model_power). Veri dosyası gerekmez;
her test kendi küçük yapay verisini kurar.

Çalıştırma (proje kökünden):  python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import ml_cluster as mc  # noqa: E402
import ml_conformal as cf  # noqa: E402
import model_power as pw  # noqa: E402
import model_triangulation as tg  # noqa: E402


# ---------------------------------------------------------------------------
class TestTriangulation(unittest.TestCase):
    def setUp(self):
        # 2 maç, -3..+3 saatleri. A (kontrol günü) ve C (ML) etkileri bilinen değerler.
        rows_h, rows_p = [], []
        t0 = {"m1": pd.Timestamp("2024-03-02 19:00"), "m2": pd.Timestamp("2024-03-09 19:00")}
        for mid, eff in (("m1", -10.0), ("m2", -20.0)):
            for r in range(-3, 4):
                post = r in (2, 3)
                a = eff if post else eff / 4
                rows_h.append(dict(match_id=mid, stadium_id="GS", rel_hour=r, match_speed=40.0, baseline=40.0,
                                   diff_pct=a))
                pred = 40.0 / (1 + (a + 1.0) / 100)          # C = A + 1 yüzde puan
                rows_p.append(dict(datetime_local=t0[mid] + pd.Timedelta(hours=r), stadium_id="GS", fold="Kat 2",
                                   speed=40.0, match_here=1, own_stadium=1, rel_hour=r, match_id=mid, pred_MLB=pred))
        self.h = pd.DataFrame(rows_h)
        self.p = pd.DataFrame(rows_p)
        self.p["ml_pct"] = 100 * (self.p.speed / self.p.pred_MLB - 1)

    def test_join_and_per_match(self):
        x = tg.join_hourly(self.h, self.p)
        self.assertEqual(len(x), 14)
        pm = tg.per_match(x).set_index(["match_id", "window"])
        self.assertAlmostEqual(pm.at[("m1", "post"), "A"], -10.0)
        self.assertAlmostEqual(pm.at[("m1", "post"), "C"], -9.0, places=6)
        self.assertAlmostEqual(pm.at[("m2", "pre"), "A"], -5.0)

    def test_per_match_needs_half_window(self):
        x = tg.join_hourly(self.h, self.p)
        x = x[~((x.match_id == "m1") & (x.rel_hour.isin([-3, -2])))]   # m1: maç öncesinin 3 saatinden 1'i kaldı
        pm = tg.per_match(x)
        self.assertFalse(((pm.match_id == "m1") & (pm.window == "pre")).any())
        self.assertTrue(((pm.match_id == "m2") & (pm.window == "pre")).any())

    def test_agreement(self):
        rng = np.random.default_rng(0)
        a = rng.normal(-10, 5, 40)
        pm = pd.DataFrame(dict(match_id=[str(i) for i in range(40)] * 3, stadium_id="GS",
                               window=np.repeat(["pre", "during", "post"], 40), A=np.tile(a, 3), C=np.tile(a + 1, 3)))
        g = tg.agreement(pm, rng, n_boot=200).set_index("window")
        self.assertAlmostEqual(g.at["post", "pearson_r"], 1.0)
        self.assertAlmostEqual(g.at["post", "mean_diff_C_minus_A"], 1.0)


# ---------------------------------------------------------------------------
def three_types(n_each=30, seed=0):
    """Üç bilinen eğri tipi + gürültü: etkisiz, kısa keskin, uzun ağır."""
    rng = np.random.default_rng(seed)
    hrs = np.array(mc.REL_HOURS)
    flat = np.zeros(13)
    sharp = np.where(np.isin(hrs, [2]), -25.0, 0.0) + np.where(hrs < 0, -8.0, 0.0)
    long_ = np.where(np.isin(hrs, [2, 3, 4]), -30.0, 0.0) + np.where(hrs < 2, -12.0, 0.0)
    curves, truth = [], []
    for k, c in enumerate((flat, sharp, long_)):
        for _ in range(n_each):
            curves.append(c + rng.normal(0, 1.5, 13))
            truth.append(k)
    ids = [f"m{i}" for i in range(len(curves))]
    X = pd.DataFrame(curves, index=ids, columns=mc.REL_HOURS)
    meta = pd.DataFrame(dict(stadium_id=np.repeat(["KAS", "FB", "GS"], n_each), fans_allowed=1, is_derby=0,
                             is_weekend=np.tile([0, 1], len(ids) // 2), kickoff_hour=19), index=ids)
    return X, meta, np.array(truth)


class TestCluster(unittest.TestCase):
    def test_recovers_types_and_orders(self):
        from sklearn.metrics import adjusted_rand_score
        X, meta, truth = three_types()
        km = mc.fit_kmeans(X.to_numpy(), 3)
        lab = mc.order_labels(X, km.labels_)
        self.assertAlmostEqual(adjusted_rand_score(truth, lab), 1.0)
        self.assertEqual(set(lab[truth == 0]), {1})      # etkisiz tip = Küme 1
        self.assertEqual(set(lab[truth == 2]), {3})      # en ağır tip = son küme

    def test_recovery_hour(self):
        c = pd.Series([0, 0, -20, -10, -4, 0], index=[-1, 0, 1, 2, 3, 4], dtype=float)
        self.assertEqual(mc.recovery_hour(c), 3)
        self.assertTrue(np.isnan(mc.recovery_hour(pd.Series([0, -2, -3, 0], index=[0, 1, 2, 3], dtype=float))))
        self.assertTrue(np.isnan(mc.recovery_hour(pd.Series([0, -20, -15], index=[0, 1, 2], dtype=float))))

    def test_choose_table_and_prediction(self):
        X, meta, truth = three_types()
        sel = mc.choose_table(X, np.random.default_rng(0), n_stab=5)
        self.assertEqual(sel.k.tolist(), list(mc.K_RANGE))
        self.assertEqual(sel.set_index("k").silhouette.idxmax(), 3)
        meta["cluster"] = mc.order_labels(X, mc.fit_kmeans(X.to_numpy(), 3).labels_)
        pr = mc.predict_cluster(meta, n_repeats=2).set_index("model")
        self.assertGreater(pr.at["Lojistik regresyon", "accuracy"], 0.95)   # küme = stadyum
        self.assertLess(pr.at["Çoğunluk sınıfı", "accuracy"], 0.5)
        prof, summ = mc.describe(X, meta, None)
        self.assertEqual(summ.n_matches.sum(), len(X))
        self.assertEqual(len(prof), 3 * 13)


# ---------------------------------------------------------------------------
def conformal_frame(n_per_fold=3000, seed=1):
    """İki kat. Maç penceresi saatlerinde hata 4 kat büyük (maç bilgisi olmayan modelin yaşadığı durum)."""
    rng = np.random.default_rng(seed)
    rows = []
    for fold, start in (("Kat 1", "2023-01-01"), ("Kat 2", "2024-01-01")):
        t = pd.date_range(start, periods=n_per_fold, freq="h")
        is_match = np.arange(n_per_fold) % 10 == 0
        sd = np.where(is_match, 8.0, 2.0)
        truth = 40 + rng.normal(0, 3, n_per_fold)
        rows.append(pd.DataFrame(dict(datetime_local=t, stadium_id="GS", fold=fold, speed=truth + rng.normal(0, sd),
                                      match_here=is_match.astype(int), own_stadium=np.where(is_match, 1.0, np.nan),
                                      rel_hour=np.where(is_match, 2.0, np.nan), match_id=np.where(is_match, "m", None),
                                      pred_MLB=truth, pred_MLM=truth)))
    return pd.concat(rows, ignore_index=True)


class TestConformal(unittest.TestCase):
    def test_quantile(self):
        s = np.arange(1, 10)                        # 9 skor
        self.assertEqual(cf.conformal_q(s, 0.1), 9)  # ceil(10 * 0,9) = 9
        self.assertEqual(cf.conformal_q(s, 0.2), 8)
        self.assertTrue(np.isinf(cf.conformal_q(s[:5], 0.1)))   # 5 skor %90 için yetmez

    def test_standard_vs_mondrian(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ml_predictions.csv"
            conformal_frame().to_csv(path, index=False)
            cal, test, info = cf.load(path)
        self.assertEqual(info["calibration_fold"], "Kat 1")
        self.assertEqual((cal.grp == "mac").sum(), 300)
        cov, th = cf.run_hourly(cal, test)
        c = cov[cov.alpha == 0.1].set_index(["method", "group"]).coverage
        # standart aralık her yerde aynı genişlikte: maç saatlerinde eksik kapsar
        self.assertLess(c[("Standart, maç bilgisi yok", "Maç penceresi (-3..+3)")], 0.7)
        # Mondrian: her grup kendi hatasıyla kalibre, iki grupta da ~%90
        for g in ("Normal saatler", "Maç penceresi (-3..+3)"):
            self.assertGreater(c[("Mondrian, maç bilgisi var", g)], 0.85)
            self.assertLess(c[("Mondrian, maç bilgisi var", g)], 0.95)
        t = th[(th.method == "Mondrian, maç bilgisi var") & (th.alpha == 0.1)].set_index("grp").q
        self.assertGreater(t["mac"], 3 * t["normal"])

    def test_match_level(self):
        rows = []
        for fold, mids in (("Kat 1", ["a", "b", "c"]), ("Kat 2", ["d"])):
            for i, m in enumerate(mids):
                for r in (2, 3):
                    rows.append(dict(match_id=m, stadium_id="GS", speed=30.0 + i, pred_MLM=31.0, pred_MLB=40.0,
                                     post=True, fold=fold))
        d = pd.DataFrame(rows)
        mt, ms = cf.match_level(d[d.fold == "Kat 1"], d[d.fold == "Kat 2"], alpha=0.5)
        r = mt.iloc[0]
        self.assertAlmostEqual(r.pred_slow, -9.0)
        self.assertAlmostEqual(r.actual_slow, -10.0)
        self.assertAlmostEqual(r.q, 1.0)              # kalibrasyon skorları 1, 0, 1 -> ceil(4 * 0,5) = 2. küçük
        self.assertTrue(bool(r.covered) and bool(r.excludes_zero))


# ---------------------------------------------------------------------------
class TestPower(unittest.TestCase):
    def test_signed_rank_matches_scipy(self):
        from scipy.stats import wilcoxon
        x = np.random.default_rng(3).normal(-0.3, 1, 60)
        try:
            ref = wilcoxon(x, alternative="less", method="asymptotic", correction=False).pvalue
        except ValueError:      # eski scipy
            ref = wilcoxon(x, alternative="less", method="approx", correction=False).pvalue
        self.assertAlmostEqual(float(pw.signed_rank_p_less(x)[0]), float(ref), places=10)

    def test_hodges_lehmann(self):
        self.assertEqual(pw.hodges_lehmann(np.array([1.0, 2.0, 3.0])), 2.0)
        self.assertEqual(pw.hodges_lehmann(np.array([0.0, 0.0, 10.0])), 2.5)

    def test_size_and_mde(self):
        rng = np.random.default_rng(4)
        x = rng.normal(3.0, 5.0, 60)                   # konum fark etmez: simülasyon sıfırlar
        idx = rng.integers(0, 60, (3000, 60))
        self.assertAlmostEqual(pw.sim_power(x, 0.0, idx), pw.ALPHA, delta=0.02)
        m_w = pw.wilcoxon_mde(x, idx)
        m_t = pw.t_mde(float(x.std(ddof=1)), 60)
        self.assertAlmostEqual(m_w / m_t, 1.0, delta=0.15)   # normal veride Wilcoxon ~ t
        self.assertGreaterEqual(pw.sim_power(x, m_w, idx), pw.POWER)
        self.assertGreater(pw.sim_power(x, 3 * m_w, idx), 0.99)

    def test_panel_mde(self):
        p = pd.DataFrame(dict(stadium_id=["KAS"], window=["post"], n_matches=[50], coef=[-0.01], se=[0.01],
                              effect_pct=[-1.0], effect_pct_low=[-3.0], effect_pct_high=[1.0], p_one_sided=[0.16]))
        t = pw.panel_table(p)
        self.assertAlmostEqual(t.mde_pct.iloc[0], 100 * (1 - np.exp(-pw.z_sum() * 0.01)))
        self.assertAlmostEqual(pw.z_sum(), 1.6449 + 0.8416, places=3)


if __name__ == "__main__":
    unittest.main()
