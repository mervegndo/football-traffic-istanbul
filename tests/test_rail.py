"""Raylı sistem eki (src/collect_rail.py, src/model_rail.py) için kontroller. Veri dosyası gerekmez.

Çalıştırma (proje kökünden):  python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import collect_rail as cr  # noqa: E402
import model_rail as mr  # noqa: E402

T = pd.Timestamp


class TestCollector(unittest.TestCase):
    def test_tidy(self):
        base = dict(line="M2-YENIKAPI-HACIOSMAN", transaction_year="2023", passanger_cnt="10")
        recs = [dict(base, station_number="ST3-ST3", transaction_month="3", transaction_day="5", passage_cnt="2652"),
                dict(base, station_number="ST3-ST3", transaction_month="03", transaction_day="05", passage_cnt="100"),
                dict(base, station_number="XXX-XXX", transaction_month="3", transaction_day="5", passage_cnt="9"),
                dict(base, station_number="KTS-KTT", transaction_month="12", transaction_day="31", passage_cnt="1,207",
                     passanger_cnt=None)]
        d = cr.tidy(recs)
        self.assertEqual(d.station_number.tolist(), ["ST3-ST3", "KTS-KTT"])     # tanınmayan istasyon atıldı
        self.assertEqual(d.passages.tolist(), [2752, 1207])                     # turnike satırları toplandı
        self.assertEqual(d.passengers.tolist(), [20, 0])
        self.assertEqual(d.date.tolist(), ["2023-03-05", "2023-12-31"])
        c = cr.compare(d, d)
        self.assertEqual(sum(v for k, v in c.items() if k not in ("snapshot", "downloaded")), 0)

    def test_station_table(self):
        self.assertEqual(set(mr.PRIMARY), {"GS", "FB", "BJK", "KAS", "IBFK"})
        for sid, grp in mr.PRIMARY.items():
            sts = mr.groups_of()[grp]
            self.assertTrue(all(cr.STATIONS[s][0] == sid and cr.STATIONS[s][2] for s in sts))
        self.assertEqual(set(mr.GROUP_LABEL), set(mr.groups_of()))


def rail_frame(days, values: dict) -> pd.DataFrame:
    """values: station_number -> fonksiyon(gün) -> giriş sayısı (None = o gün veri yok)."""
    rows = []
    for d in days:
        for st, f in values.items():
            v = f(d)
            if v is not None:
                rows.append(dict(date=d, station_number=st, line="L", passages=v, passengers=v))
    return pd.DataFrame(rows)


class TestModel(unittest.TestCase):
    def setUp(self):
        self.days = pd.date_range("2023-01-01", "2023-03-31")
        self.match_day = T("2023-02-05")          # Pazar
        bump = lambda d: 6000 if d == self.match_day else 0  # noqa: E731
        vals = {s: (lambda d, s=s: 1000 + (300 if d.weekday() == 6 else 0) + (bump(d) if s == "ST3-ST3" else 0))
                for s in ("ST1-ST1", "ST2-ST2", "ST3-ST3")}
        vals["LYS-LYS"] = lambda d: 500
        vals["L1S-L1S"] = lambda d: None if d == self.match_day else 500     # eksik gün -> grup boş
        self.r = rail_frame(self.days, vals)
        self.g = mr.daily_groups(self.r)
        self.m = pd.DataFrame(dict(match_id=["A"], stadium_id=["GS"], season=["2022-23"], date=[self.match_day],
                                   kickoff_local=[self.match_day + pd.Timedelta(hours=19)], is_derby=[0]))
        self.controls = pd.DataFrame(dict(match_id=["A"] * 4, control_date=[
            self.match_day + pd.Timedelta(weeks=k) for k in (-2, -1, 1, 2)]))

    def test_daily_groups(self):
        self.assertEqual(self.g.at[self.match_day, "GS_seyrantepe"], 3 * 1300 + 6000)
        self.assertTrue(np.isnan(self.g.at[self.match_day, "GS_sanayi"]))
        self.assertEqual(self.g.at[T("2023-02-06"), "GS_sanayi"], 1000)
        self.assertTrue(self.g["FB_sogutlucesme"].isna().all())           # bu istasyonlar veride yok

    def test_match_effects_and_placebo(self):
        e = mr.match_effects(self.g, self.m, self.controls, blackout=set())
        x = e[(e.group == "GS_seyrantepe")].set_index("shift")
        self.assertAlmostEqual(x.at[0, "delta"], 6000)
        self.assertAlmostEqual(x.at[0, "control"], 3900)
        self.assertAlmostEqual(x.at[-1, "delta"], 0)                     # bir gün önce: fark yok
        self.assertEqual(x.at[0, "n_controls"], 4)
        self.assertTrue(bool(x.at[0, "primary"]))
        self.assertFalse(((e.group == "GS_sanayi") & (e["shift"] == 0)).any())   # maç günü verisi eksik

    def test_neighbor_adjusted(self):
        e = mr.match_effects(self.g, self.m, self.controls, blackout=set(), shifts=[-1, 0, 1])
        a = mr.neighbor_adjusted(e).set_index("group")
        self.assertAlmostEqual(a.at["GS_seyrantepe", "adj_log_ratio"], np.log(9900 / 3900))
        self.assertNotIn("GS_sanayi", a.index)                           # maç günü verisi yok

    def test_blackout(self):
        bo = {("GS", self.match_day + pd.Timedelta(weeks=1)), ("GS", self.match_day + pd.Timedelta(weeks=2))}
        e = mr.match_effects(self.g, self.m, self.controls, blackout=bo, shifts=[0])
        self.assertTrue(e.empty)                                          # 2 kontrol kaldı (< 3)
        bo = {("GS", self.match_day + pd.Timedelta(days=1))}             # ertesi gün başka bir etkinlik
        e = mr.match_effects(self.g, self.m, self.controls, blackout=bo, shifts=[0, 1])
        self.assertEqual(e[e.group == "GS_seyrantepe"]["shift"].tolist(), [0])

    def test_summary_and_share(self):
        rng = np.random.default_rng(0)
        rows = []
        for i in range(20):
            rows.append(dict(match_id=str(i), stadium_id="GS", group="GS_seyrantepe", primary=True, shift=0,
                             control=1000.0, delta=500.0 + i, log_ratio=np.log((1500.0 + i) / 1000)))
            rows.append(dict(match_id=str(i), stadium_id="GS", group="GS_seyrantepe", primary=True, shift=-1,
                             control=1000.0, delta=(-1) ** i * 5.0, log_ratio=np.log((1000 + (-1) ** i * 5) / 1000)))
            # KAS: maç günü de bir gün önce de aynı küçük kayma (+%3) -> ham test anlamlı, komşu günlere göre değil
            noise = (-1) ** i * 0.002 * (i % 5 + 1)
            rows.append(dict(match_id=str(i), stadium_id="KAS", group="KAS_sishane", primary=True, shift=0,
                             control=1000.0, delta=30.0, log_ratio=0.03 + noise))
            rows.append(dict(match_id=str(i), stadium_id="KAS", group="KAS_sishane", primary=True, shift=-1,
                             control=1000.0, delta=30.0, log_ratio=0.03))
        e = pd.DataFrame(rows)
        full = mr.summarize(e, rng, n_boot=200)
        k = full[(full.group == "KAS_sishane") & (full["shift"] == 0)].iloc[0]
        self.assertLess(k.p_wilcoxon, 1e-3)
        self.assertGreater(k.adj_p_wilcoxon, 0.05)
        self.assertEqual(mr.clear_stadiums(full), {"GS"})
        s = full[full.group == "GS_seyrantepe"].set_index("shift")
        self.assertEqual(s.at[0, "share_higher"], 1.0)
        self.assertLess(s.at[0, "p_wilcoxon"], 1e-3)
        self.assertGreater(s.at[-1, "p_wilcoxon"], 0.05)
        self.assertTrue(np.isnan(s.at[-1, "p_holm"]))                     # Holm sadece maç günü
        att = pd.DataFrame(dict(match_id=[str(i) for i in range(20)], attendance=[10000.0 + 100 * i for i in range(20)]))
        sh, per = mr.rail_share(e[e.group == "GS_seyrantepe"], att)
        self.assertAlmostEqual(sh.median_share.iloc[0], per.share.median())
        self.assertAlmostEqual(sh.slope.iloc[0], 0.01, places=6)          # 100 seyirci -> 1 yolcu


if __name__ == "__main__":
    unittest.main()
