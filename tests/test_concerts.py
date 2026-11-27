"""Konser eki (src/model_concerts.py) için kontroller. Veri dosyası gerekmez (data/external anlık görüntüsü hariç).

Çalıştırma (proje kökünden):  python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import model_concerts as mc  # noqa: E402


class TestVenues(unittest.TestCase):
    def test_links(self):
        lk = mc.venue_links()
        get = lambda v, s: lk[(lk.venue_key == v) & (lk.stadium_id == s)]  # noqa: E731
        self.assertEqual(int(get("KCP", "BJK").ring.iloc[0]), 1)        # KüçükÇiftlik ~430 m
        self.assertEqual(int(get("BJK_STADIUM", "BJK").ring.iloc[0]), 0)
        self.assertEqual(int(get("HARBIYE", "BJK").ring.iloc[0]), 2)
        for v in ("UNIQ", "VW_ARENA", "VADI"):
            self.assertFalse(get(v, "GS").empty, f"{v} Seyrantepe'ye bağlanmalı")
        # Kadıköy ve Başakşehir'e hiçbir mekan bağlanmıyor
        self.assertFalse(lk.stadium_id.isin(["FB", "IBFK"]).any())
        # Uzaklık ile halka tutarlı: halka 0-1 mekanları 1 km'den yakın
        self.assertTrue((lk[lk.ring <= 1].dist_km < 1.0).all())

    def test_snapshot_file(self):
        c = pd.read_csv(mc.CONCERTS_CSV, parse_dates=["date"])
        self.assertTrue(set(c.venue_key) <= set(mc.VENUES))
        self.assertFalse(c.url.duplicated().any(), "aynı setlist iki kez")
        self.assertGreaterEqual(c.date.min(), pd.Timestamp("2020-08-01"))   # İBB verisinin içinde
        self.assertLess(c.date.max(), pd.Timestamp("2025-02-01"))
        self.assertEqual(set(c.source), {"setlist.fm"})


class TestConcertHours(unittest.TestCase):
    def setUp(self):
        self.links = mc.venue_links()
        self.conc = pd.DataFrame({"venue_key": ["KCP", "HARBIYE"], "date": pd.to_datetime(["2023-05-05"] * 2),
                                  "n_setlists": [1, 1], "artists": ["A", "B"]})

    def test_evening_crosses_midnight(self):
        h = mc.evening_hours(pd.Timestamp("2023-05-05"))
        self.assertEqual(h[0], pd.Timestamp("2023-05-05 18:00"))
        self.assertEqual(h[-1], pd.Timestamp("2023-05-06 00:00"))
        self.assertEqual(len(h), 7)                                     # 21:00 etrafında -3..+3

    def test_hours_table(self):
        ch = mc.concert_hours(self.conc, self.links, {"BJK": {"KAS"}, "KAS": {"BJK"}})
        bjk = ch[ch.stadium_id == "BJK"].set_index("datetime_local")
        self.assertEqual(len(bjk), 7)                                   # iki konser aynı saatlerde: tek satır
        self.assertEqual(int(bjk.loc["2023-05-05 21:00", "concert_rel"]), 0)
        self.assertEqual(int(bjk.loc["2023-05-06 00:00", "concert_rel"]), 3)
        self.assertEqual(int(bjk.ring.max()), 1)                        # en yakın mekan (KCP, halka 1) tutulur
        self.assertEqual(bjk.groups.iloc[0], "HARBIYE+KCP")
        # KAS: KCP halka 2 (kendi eşlemesi), Harbiye yalnızca ortak hücreler üzerinden (halka 3)
        kas = ch[ch.stadium_id == "KAS"]
        self.assertEqual(int(kas.ring.min()), 2)
        self.assertFalse(ch.stadium_id.isin(["FB", "GS", "IBFK"]).any())

    def test_window_hit(self):
        from build_dataset import window_hours
        ch = mc.concert_hours(self.conc, self.links)
        s = set(zip(ch.stadium_id, ch.datetime_local))
        self.assertTrue(mc.window_hit("BJK", window_hours(pd.Timestamp("2023-05-05 19:00")), s))   # 16-22
        self.assertFalse(mc.window_hit("BJK", window_hours(pd.Timestamp("2023-05-05 13:00")), s))  # 10-16
        self.assertFalse(mc.window_hit("FB", window_hours(pd.Timestamp("2023-05-05 19:00")), s))

    def test_ml_features(self):
        ch = mc.concert_hours(self.conc, self.links)
        d = pd.DataFrame({"stadium_id": ["BJK", "BJK", "FB"],
                          "datetime_local": pd.to_datetime(["2023-05-05 22:00", "2023-05-05 12:00",
                                                            "2023-05-05 22:00"])})
        f = mc.add_concert_features(d, ch)
        self.assertEqual(f.concert_here.tolist(), [1, 0, 0])
        self.assertEqual(f.concert_rel.tolist(), [1, -99, -99])
        self.assertEqual(f.concert_ring.tolist(), [1, -1, -1])
        self.assertEqual(len(f), len(d))                                # satır sayısı değişmez

    def test_season(self):
        self.assertEqual(mc.season_of(pd.Timestamp("2023-05-05")), "2022-23")
        self.assertEqual(mc.season_of(pd.Timestamp("2023-08-05")), "2023-24")


if __name__ == "__main__":
    unittest.main()
