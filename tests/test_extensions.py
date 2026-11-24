"""Final ekleri için kontroller: seyirci eşleştirme, mesafe, permütasyon yardımcıları, ML saat bayrakları.

Çalıştırma (proje kökünden):  python -m unittest discover -s tests -v
Gerçek veri gerekmez; küçük, sonucu bilinen örnekler kullanılır.
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from collect_attendance import club_key
from ml_predict import hourly_flags_from_intervals
from model_extensions import _group_demean, haversine_km


class TestClubKey(unittest.TestCase):
    def test_sponsor_names_match_wikipedia_names(self):
        pairs = [("BITEXEN ANTALYASPOR", "Antalyaspor"), ("MEDİPOL BAŞAKŞEHİR FK", "İstanbul Başakşehir"),
                 ("RAMS BAŞAKŞEHİR FUTBOL KULÜBÜ", "Başakşehir"), ("İSTANBULSPOR A.Ş.", "İstanbulspor"),
                 ("ÇAYKUR RİZESPOR A.Ş.", "Çaykur Rizespor"), ("GAZİANTEP FUTBOL KULÜBÜ A.Ş.", "Gaziantep F.K."),
                 ("ÖZNUR KABLO YENİ MALATYASPOR", "Yeni Malatyaspor"), ("MKE ANKARAGÜCÜ", "Ankaragücü"),
                 ("BÜYÜKŞEHİR BELEDİYE ERZURUMSPOR", "BB Erzurumspor"), ("İKAS EYÜPSPOR", "Eyüpspor")]
        for tff, wiki in pairs:
            self.assertIsNotNone(club_key(tff), tff)
            self.assertEqual(club_key(tff), club_key(wiki), (tff, wiki))

    def test_basaksehir_is_not_istanbulspor(self):
        self.assertEqual(club_key("İstanbul Başakşehir"), "BASAKSEHIR")
        self.assertEqual(club_key("İstanbulspor"), "ISTANBULSPOR")


class TestDistance(unittest.TestCase):
    def test_haversine_known_values(self):
        self.assertAlmostEqual(haversine_km(41.0, 29.0, 41.0, 29.0), 0.0, places=6)
        # 1 derece enlem ~ 111,2 km
        self.assertAlmostEqual(haversine_km(41.0, 29.0, 42.0, 29.0), 111.19, delta=0.1)
        # Kadıköy (FB) - Seyrantepe (GS) yaklaşık 13 km
        self.assertAlmostEqual(haversine_km(40.98778, 29.03694, 41.10278, 28.99056), 13.3, delta=0.5)


class TestGroupDemean(unittest.TestCase):
    def test_matches_pandas_groupby(self):
        rng = np.random.default_rng(0)
        g = rng.integers(0, 50, 1000)
        a = rng.normal(size=(1000, 3))
        ref = a - pd.DataFrame(a).groupby(g).transform("mean").to_numpy()
        np.testing.assert_allclose(_group_demean(a, g, 50), ref, atol=1e-12)
        np.testing.assert_allclose(_group_demean(a[:, 0], g, 50), ref[:, 0], atol=1e-12)


class TestHourlyFlags(unittest.TestCase):
    def test_interval_overlap(self):
        hours = pd.Series(pd.date_range("2024-01-01 18:00", periods=6, freq="h"))
        flags = hourly_flags_from_intervals(hours, [(pd.Timestamp("2024-01-01 19:30"), pd.Timestamp("2024-01-01 21:00"))])
        # 19:00 kutusu (19:30 başlıyor) ve 20:00 kutusu dahil; 21:00 kutusu dahil değil
        self.assertEqual(list(flags), [0, 1, 1, 0, 0, 0])


if __name__ == "__main__":
    unittest.main()
