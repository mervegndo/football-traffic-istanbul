"""Yol kapama eki (src/model_closures.py) için kontroller. Veri dosyası gerekmez (data/external anlık görüntüsü hariç).

Çalıştırma (proje kökünden):  python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import model_closures as mc  # noqa: E402
from collect_ibb import STADIUMS  # noqa: E402

T = pd.Timestamp
ROAD = "Yolun Trafiğe Kapanması"


class TestCategory(unittest.TestCase):
    def test_turkish_lower(self):
        self.assertEqual(mc.tr_lower("DOLMABAHÇE TÜNELİ"), "dolmabahçe tüneli")
        self.assertEqual(mc.tr_lower("KIZILTOPRAK"), "kızıltoprak")

    def test_examples(self):
        cases = [
            (ROAD, "Vodafone Park Stadyumu'nda Yapılacak Olan Müsabaka Nedeniyle Dolmabahçe Tüneli Her İki Yönlü "
                   "Trafiğe Kapalıdır", "M"),
            ("Haber", "VODAFONE PARK FUTBOL MÜSABAKASI", "M"),
            (ROAD, "Beşiktaş Tüpraş Stadyumunda yapılacak müsabaka nedeni ile stadyum çevresi trafiğe kapatılmıştır.", "M"),
            ("Haber", "KüçükÇiftlik Park'ta düzenlenecek konser nedeniyle Maçka yönü kapalıdır", "K"),
            ("Haber", "HAYDİ İSTANBUL MARATONA!", "E"),
            ("Etkinlik (Geçit, koşu, miting vb.)", "Etkinlik (Geçit, koşu, miting vb.)", "E"),
            (ROAD, "Vodafone Park Stadyum Çevresi Etkinlik Nedeniyle Trafiğe Kapalıdır.", "E"),
            (ROAD, "Piyalepaşa Tünel-Kağıthane Yönü,bakım - onarım çalışması nedeniyle tüm şeritler trafiğe kapatılmıştır.", "B"),
            ("Haber", "Yeni Galata ve Atatürk Köprüleri 02:30-03:30 saatleri arasında deniz trafiğine açılacaktır.", "X"),
            # tuzaklar: "Maçka" maç değil, "yaşanmaktadır" anma değil, "alt geçit" ve "Cumhuriyet Caddesi" tören değil
            (ROAD, "Dolmabahçe Tüneli, Bomonti - Dolmabahçe yönü, Taksim, Maçka, Nişantaşı dönüş yolu trafiğe kapatılmıştır.", "D"),
            (ROAD, "TEM Seyrantepe-Maslak Yönü, sağ şerit trafiğe kapatılmıştır. Bölgede yoğun trafik yaşanmaktadır.", "D"),
            (ROAD, "Taksim Cumhuriyet Caddesi Alt Geçit Şişli yönü, sağ şerit trafiğe kapatılmıştır.", "D"),
            (ROAD, "Olumsuz hava koşulları nedeniyle yol trafiğe kapatılmıştır.", "D"),
        ]
        for typ, title, want in cases:
            self.assertEqual(mc.category(typ, title), want, title)

    def test_title_stadiums(self):
        self.assertEqual(mc.title_stadiums("Ülker Fenerbahçe Şükrü Saraçoğlu Stadyumunda"), ["FB"])
        self.assertEqual(mc.title_stadiums("Ali Sami Yen Spor Kompleksi RAMS Park Stadyumunda"), ["GS"])
        self.assertEqual(mc.title_stadiums("Beşiktaş Tüpraş Stadyumu’nda"), ["BJK"])
        self.assertEqual(mc.title_stadiums("Fenerbahçe sahil yolu"), [])        # semt adı stadyum değil


class TestIntervals(unittest.TestCase):
    def test_clock_range_next_night(self):
        iv = mc.closure_intervals(T("2021-01-18 17:03:41"), T("2021-01-19 03:30"),
                                  "Yeni Galata ve Atatürk Köprüleri 19.01.2021 tarihinde 02:30-03:30 saatleri arasında")
        self.assertEqual(iv, [(T("2021-01-19 02:30"), T("2021-01-19 03:30"))])

    def test_clock_range_last_day(self):
        iv = mc.closure_intervals(T("2024-05-10 09:00"), T("2024-05-12 12:00"),
                                  "12 Mayıs Pazar günü gerçekleştirilecek koşu nedeniyle Üsküdar'da 07.15 -11.30 saatleri")
        self.assertEqual(iv, [(T("2024-05-12 07:15"), T("2024-05-12 11:30"))])

    def test_duration_rules(self):
        self.assertEqual(mc.closure_intervals(T("2022-08-13 20:21"), T("2022-08-13 23:47"), "x"),
                         [(T("2022-08-13 20:21"), T("2022-08-13 23:47"))])
        # önceden yapılan duyuru (12 saatten uzun): son 12 saat
        self.assertEqual(mc.closure_intervals(T("2022-11-03 14:02"), T("2022-11-06 17:31"), "HAYDİ İSTANBUL MARATONA!"),
                         [(T("2022-11-06 05:31"), T("2022-11-06 17:31"))])
        # bitiş başlangıçtan önce, bitiş yok veya 96 saatten uzun: başlangıçtan itibaren 6 saat
        for end in (T("2022-01-01 10:00"), None, T("2022-02-01 12:00")):
            self.assertEqual(mc.closure_intervals(T("2022-01-01 12:00"), end, "x"),
                             [(T("2022-01-01 12:00"), T("2022-01-01 18:00"))])

    def test_hours_of(self):
        self.assertEqual(len(mc.hours_of(T("2022-08-13 20:21"), T("2022-08-13 23:47"))), 4)    # 20, 21, 22, 23
        self.assertEqual(list(mc.hours_of(T("2022-08-13 20:00"), T("2022-08-13 22:00"))),
                         [T("2022-08-13 20:00"), T("2022-08-13 21:00")])


class TestLinking(unittest.TestCase):
    def setUp(self):
        bjk, fb = STADIUMS["BJK"], STADIUMS["FB"]
        self.u = mc.classify(pd.DataFrame({
            "announcement_id": [1, 2, 3, 4],
            "type": [ROAD] * 4,
            "start_local": [T("2023-11-12 15:30"), T("2023-11-09 15:12"), T("2023-11-14 20:00"), T("2023-11-12 15:00")],
            "end_local": [T("2023-11-12 23:00"), T("2023-11-09 23:00"), T("2023-11-14 23:00"), T("2023-11-12 22:00")],
            # 1 ve 2: tünel noktası (stadyumun halka 0-2'si dışında) ama başlıkta stadyum adı var
            "latitude": [41.058099, 41.058099, bjk[0], fb[0]],
            "longitude": [28.974936, 28.974936, bjk[1], fb[1]],
            "title": ["Beşiktaş Tüpraş Stadyumu'nda yapılacak olan müsabaka nedeniyle Dolmabahçe Tüneli kapatılmıştır",
                      "Beşiktaş Tüpraş Stadyumunda yapılacak müsabaka nedeni ile stadyum çevresi trafiğe kapatılmıştır.",
                      "Bakım onarım çalışması nedeniyle yol kapatılmıştır",
                      "Bölgede yoğun trafik yaşanmaktadır"],
        }))
        self.m = pd.DataFrame({"match_id": ["A"], "stadium_id": ["BJK"], "kickoff_local": [T("2023-11-12 19:00")]})

    def test_rings(self):
        u = self.u.set_index("announcement_id")
        self.assertEqual(u.at[1, "near"], "")                        # tünel noktası halka 0-2 dışında
        self.assertEqual(int(u.at[3, "ring_BJK"]), 0)
        self.assertIn("KAS", u.at[3, "near"].split(","))              # BJK stadyum hücresi KAS'ın halka 2'si
        self.assertEqual(u.at[4, "near"], "FB")

    def test_link_and_other_football(self):
        u = mc.link_match_closures(self.u, self.m).set_index("announcement_id")
        self.assertEqual(u.at[1, "match_id"], "A")
        self.assertAlmostEqual(u.at[1, "lead_h"], -3.5)
        self.assertIsNone(u.at[2, "match_id"])                        # 3 gün önce: başka bir futbol günü
        ofb = mc.other_football_dates(u.reset_index(), {"BJK": {"KAS"}, "KAS": {"BJK"}})
        self.assertEqual(ofb, {("BJK", T("2023-11-09")), ("KAS", T("2023-11-09"))})

    def test_closure_hours(self):
        u = mc.link_match_closures(self.u, self.m)
        h = mc.closure_hours(u[~u.cat.isin(["M", "X"])], "EKB")
        hs = set(zip(h.stadium_id, h.datetime_local))
        self.assertIn(("BJK", T("2023-11-14 21:00")), hs)
        self.assertIn(("KAS", T("2023-11-14 21:00")), hs)
        self.assertFalse(h.stadium_id.eq("FB").any())                 # FB'deki duyuru D, EKB'de yok
        self.assertTrue(mc.window_hit("BJK", pd.date_range("2023-11-14 19:00", periods=7, freq="h"), hs))
        self.assertFalse(mc.window_hit("BJK", pd.date_range("2023-11-14 12:00", periods=7, freq="h"), hs))


class TestSnapshot(unittest.TestCase):
    def test_snapshot_file(self):
        u = mc.load_closures()
        self.assertEqual(len(u), 825)
        self.assertTrue(u.announcement_id.is_unique)
        self.assertGreaterEqual(u.start_local.min(), T("2020-07-01"))
        self.assertLess(u.start_local.max(), T("2025-02-01"))
        self.assertTrue(set(u.type) <= {ROAD, "Haber", "Diğer", "Etkinlik (Geçit, koşu, miting vb.)",
                                        "Kontrollü Kapama (Protokol)"})
        self.assertTrue((u.title.str.len() <= 140).all())
        near = [min(mc.km((a, b), xy) for xy in STADIUMS.values()) for a, b in zip(u.latitude, u.longitude)]
        self.assertLessEqual(max(near), 4.0 + 1e-6)


class TestCollector(unittest.TestCase):
    def test_tidy_filters(self):
        import collect_uym as cu
        fb = STADIUMS["FB"]
        rec = dict(announcement_type_desc="Haber", announcement_starting_datetime="2023-01-01T10:00:00",
                   announcement_ending_datetime="2023-01-01T12:00:00", announcement_title="  Kadıköy   yolu ",
                   latitude=fb[0], longitude=fb[1])
        recs = [dict(rec, announcement_id=5),
                dict(rec, announcement_id=6, latitude=40.90, longitude=29.30),                 # 4 km'den uzak
                dict(rec, announcement_id=7, announcement_starting_datetime="2019-12-01T10:00:00"),  # dönem dışı
                dict(rec, announcement_id=8, announcement_title="a" * 139 + " bc")]  # 140. karakter boşluk
        d = cu.tidy(recs)
        self.assertEqual(d.announcement_id.tolist(), [5, 8])
        self.assertEqual(d.title.iloc[0], "Kadıköy yolu")
        self.assertEqual(d.title.iloc[1], "a" * 139)                                   # sondaki boşluk atıldı
        c = cu.compare(d, d)
        self.assertEqual((c["only_in_snapshot"], c["only_in_download"]), (0, 0))
        self.assertFalse(any(c["changed_fields"].values()))


if __name__ == "__main__":
    unittest.main()
