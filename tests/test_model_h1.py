"""Faz 2 kontrolleri: H1 regresyon modeli, takvim (okul tatili / Ramazan / iftar) ve etkinlik listesi.

Çalıştırma (proje kökünden):  python -m unittest discover -s tests -v
Bu testler gerçek veriye ihtiyaç duymaz. Küçük, sonucu bilinen yapay tablolar kurulur.
"""
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from collect_calendar_faz2 import RAMADAN, SCHOOL_BREAKS, build, sunset_local
from collect_events import build_events, category, clean, football_boxes, iso_date
from model_h1 import (KEY, drop_event_controls, fit_fe, iftar_flags, match_weights, stacked_panel,
                      stadium_event_dates)


def synthetic_panel(n_matches=60, n_cells=4, hours=(-3, -2, -1, 0, 1, 2, 3), n_controls=4, effect=-0.10,
                    rain_effect=-0.02, seed=1):
    """Sonucu bilinen yığılmış panel: her (maç, hücre, saat) grubunun kendi seviyesi var, maç günü
    pencerede hız exp(effect) katına iniyor, yağış her mm için rain_effect kadar etkiliyor."""
    rng = np.random.default_rng(seed)
    rows = []
    for m in range(n_matches):
        for c in range(n_cells):
            for h in hours:
                level = rng.normal(3.6, 0.3)          # grubun kendi ortalaması (FE bunu yok eder)
                for day in range(n_controls + 1):
                    is_match = int(day == 0)
                    rain = rng.exponential(0.5)
                    y = level + effect * is_match + rain_effect * rain + rng.normal(0, 0.03)
                    rows.append(dict(match_id=f"m{m}", geohash=f"g{c}", rel_hour=h, is_match=is_match,
                                     window="pre" if h < 0 else ("during" if h <= 1 else "post"),
                                     precip_mm=rain, y=y))
    x = pd.DataFrame(rows)
    x["MAC"] = x.is_match.astype(float)
    return x


class FixedEffectsModel(unittest.TestCase):
    def test_recovers_known_effect(self):
        x = synthetic_panel()
        res = fit_fe(x, ["MAC", "precip_mm"])
        self.assertAlmostEqual(res.params["MAC"], -0.10, delta=0.01)
        self.assertAlmostEqual(res.params["precip_mm"], -0.02, delta=0.005)
        self.assertEqual(res.n_clusters, 60)

    def test_within_equals_dummy_regression(self):
        """Grup ortalamasını çıkarmak, her gruba ayrı sabit (dummy) koymakla aynı katsayıyı verir."""
        x = synthetic_panel(n_matches=6, n_cells=2, hours=(-1, 0, 2), n_controls=3, seed=7)
        w = match_weights(x, "window")
        within = fit_fe(x, ["MAC", "precip_mm"], weights=w)
        group = x[KEY].astype(str).agg("|".join, axis=1)
        dummies = pd.get_dummies(group, dtype=float)
        lsdv = sm.WLS(x.y, pd.concat([x[["MAC", "precip_mm"]], dummies], axis=1), weights=w).fit()
        for t in ("MAC", "precip_mm"):
            self.assertAlmostEqual(within.params[t], lsdv.params[t], places=10)

    def test_single_group_is_match_minus_control_mean(self):
        """Tek grupta katsayı = maç günü değeri - kontrol günlerinin ortalaması (Faz 1 farkının log hali)."""
        x = pd.DataFrame(dict(match_id=["m1"] * 4 + ["m2"] * 4, geohash="g", rel_hour=0,
                              MAC=[1.0, 0, 0, 0] * 2, y=[3.40, 3.50, 3.48, 3.52, 2.90, 3.05, 2.95, 3.00]))
        res = fit_fe(x, ["MAC"])
        # iki grubun farkı: -0,10 ve -0,10 -> katsayı -0,10 (SE için en az 2 maç/küme gerekir)
        self.assertAlmostEqual(res.params["MAC"], 3.40 - np.mean([3.50, 3.48, 3.52]), places=12)

    def test_constant_regressor_is_dropped(self):
        x = synthetic_panel(n_matches=5, n_cells=1, hours=(0,), seed=3)
        x["holiday"] = 1   # grup içinde hiç değişmiyor -> tahmin edilemez, çıkarılmalı
        res = fit_fe(x, ["MAC", "holiday"])
        self.assertEqual(res.dropped_terms, ["holiday"])
        self.assertNotIn("holiday", res.params)

    def test_match_weights_sum_to_one_per_match_and_window(self):
        x = synthetic_panel(n_matches=3, n_cells=3, seed=2)
        x = x[~((x.match_id == "m0") & (x.geohash == "g2"))]   # m0'ın bir hücresi eksik olsun
        x = x.assign(w=match_weights(x, "window").values)
        per_group = x.drop_duplicates(KEY)
        totals = per_group.groupby(["match_id", "window"]).w.sum()
        self.assertTrue(np.allclose(totals, 1.0))


class PanelAndEvents(unittest.TestCase):
    def setUp(self):
        self.m = pd.DataFrame(dict(match_id=["1"], stadium_id=["FB"],
                                   kickoff_local=[pd.Timestamp("2023-10-22 19:00")],
                                   date=[pd.Timestamp("2023-10-22")]))
        self.controls = pd.DataFrame(dict(match_id=["1"] * 4, week_offset=[-2, -1, 1, 2],
                                          control_date=["2023-10-08", "2023-10-15", "2023-10-29", "2023-11-05"]))

    def test_stacked_panel_needs_match_value_and_three_controls(self):
        days = [pd.Timestamp(d) for d in ("2023-10-22", "2023-10-08", "2023-10-15", "2023-10-29", "2023-11-05")]
        rows = []
        for d in days:
            rows.append(dict(stadium_id="FB", geohash="full", ring=0, datetime_local=d + pd.Timedelta(hours=19),
                             avg_speed=30.0))
        for d in days[:3]:    # bu hücrede sadece 2 kontrol günü var -> kullanılmamalı
            rows.append(dict(stadium_id="FB", geohash="thin", ring=1, datetime_local=d + pd.Timedelta(hours=19),
                             avg_speed=30.0))
        x = stacked_panel(self.m, self.controls, pd.DataFrame(rows), rel_hours=[0])
        self.assertEqual(set(x.geohash), {"full"})
        self.assertEqual(int(x.is_match.sum()), 1)
        self.assertEqual(len(x), 5)

    def test_event_on_shared_stadium_drops_control_day(self):
        ev = pd.DataFrame(dict(stadium_id=["KAS", "CITY"],
                               start_local=pd.to_datetime(["2023-10-15 16:00", "2023-10-29 06:00"]),
                               end_local=pd.to_datetime(["2023-10-15 23:00", "2023-10-29 15:00"])))
        dates = stadium_event_dates(ev)
        self.assertIn(("BJK", pd.Timestamp("2023-10-15")), dates)   # KAS etkinliği BJK'yı da etkiler
        self.assertNotIn(("CITY", pd.Timestamp("2023-10-29")), dates)  # şehir geneli ayrı değişken
        m = self.m.assign(stadium_id="BJK")
        kept, n = drop_event_controls(self.controls, m, dates)
        self.assertEqual(n, 1)
        self.assertNotIn("2023-10-15", set(kept.control_date))

    def test_iftar_flags(self):
        cal2 = pd.DataFrame(dict(date=["2024-03-11", "2024-05-01"], ramadan=[1, 0], iftar_local=["19:13", ""]))
        x = pd.DataFrame(dict(datetime_local=pd.to_datetime(
            ["2024-03-11 18:00", "2024-03-11 19:00", "2024-03-11 20:00", "2024-05-01 19:00"])))
        x = iftar_flags(x, cal2)
        self.assertEqual(list(x.ramadan), [1, 1, 1, 0])
        self.assertEqual(list(x.pre_iftar), [1, 0, 0, 0])
        self.assertEqual(list(x.iftar), [0, 1, 0, 0])


class CalendarFaz2(unittest.TestCase):
    def test_sunset_is_sane(self):
        """İstanbul, UTC+3: yaz gündönümünde gün batımı ~20:40, kış gündönümünde ~17:40."""
        def minutes(d):
            t = sunset_local(d)
            return t.hour * 60 + t.minute
        self.assertAlmostEqual(minutes(date(2023, 6, 21)), 20 * 60 + 40, delta=5)
        self.assertAlmostEqual(minutes(date(2023, 12, 21)), 17 * 60 + 40, delta=5)

    def test_ramadan_lengths_and_iftar(self):
        for first, last, _ in RAMADAN:
            n = (date.fromisoformat(last) - date.fromisoformat(first)).days + 1
            self.assertIn(n, (29, 30))
        rows = {r["date"]: r for r in build(date(2024, 3, 10), date(2024, 4, 10))}
        self.assertEqual(rows["2024-03-10"]["ramadan"], 0)
        self.assertEqual(rows["2024-03-11"]["ramadan"], 1)
        self.assertEqual(rows["2024-04-09"]["ramadan"], 1)
        self.assertEqual(rows["2024-04-10"]["ramadan"], 0)
        iftar = datetime.strptime(rows["2024-03-11"]["iftar_local"], "%H:%M")
        self.assertTrue(datetime(1900, 1, 1, 18, 50) <= iftar <= datetime(1900, 1, 1, 19, 30))

    def test_school_breaks_are_ordered_weekend_to_weekend(self):
        """Her tatil aralığı Cumartesi başlar, Pazar biter (hafta sonları aralığın içinde) ve çakışmaz."""
        prev_end = None
        for lo, hi, *_ in SCHOOL_BREAKS:
            lo, hi = date.fromisoformat(lo), date.fromisoformat(hi)
            self.assertEqual(lo.weekday(), 5, lo)
            self.assertEqual(hi.weekday(), 6, hi)
            if prev_end is not None:
                self.assertGreater(lo, prev_end)
            prev_end = hi

    def test_earthquake_extension_in_istanbul(self):
        rows = {r["date"]: r for r in build(date(2023, 2, 17), date(2023, 2, 20))}
        self.assertEqual(rows["2023-02-17"]["school_holiday"], 1)
        self.assertEqual(rows["2023-02-20"]["school_holiday"], 0)


WIKITEXT = """
==Pre-season==
{{Football box collapsible
|round = Friendly
|date = {{Start date|2022|7|20|df=y}}
|time = 20:00
|team1 = [[Fenerbahçe S.K.|Fenerbahçe]]
|score = 2–1
|team2 = [[Kasımpaşa S.K.|Kasımpaşa]]
|stadium = [[Şükrü Saracoğlu Stadium]]
|location = [[Istanbul]]<ref>{{cite web|title=x}}</ref>
}}
==UEFA Europa League==
{{Football box
|round = Group stage
|date = 8 September 2022
|time = 19:45
|team1 = '''[[Fenerbahçe S.K.|Fenerbahçe]]'''
|score = 3–3
|team2 = Dynamo Kyiv
|stadium = [[Şükrü Saracoğlu Stadium]]
}}
"""


class EventsParser(unittest.TestCase):
    def test_football_boxes_and_clean(self):
        boxes = football_boxes(WIKITEXT)
        self.assertEqual(len(boxes), 2)
        self.assertEqual(clean(boxes[0]["team1"]), "Fenerbahçe")
        self.assertEqual(clean(boxes[0]["stadium"]), "Şükrü Saracoğlu Stadium")
        self.assertEqual(clean(boxes[0]["location"]), "Istanbul")
        self.assertEqual(clean(boxes[1]["team1"]), "Fenerbahçe")
        self.assertEqual(iso_date(boxes[1]["date"]), "2022-09-08")

    def test_category(self):
        def r(home="Fenerbahçe", round_raw="Group stage", page="2022–23 Fenerbahçe S.K. season"):
            return dict(home=home, round_raw=round_raw, wikipedia_page=page)
        self.assertEqual(category(r(home="Turkey")), "national")
        self.assertEqual(category(r(round_raw="Pre-season and friendlies Friendly")), "friendly")
        self.assertEqual(category(r(home="Eyüpspor", page="2024–25 Eyüpspor season")), "other_league")
        self.assertEqual(category(r()), "europe_or_cup")

    def test_build_events_windows(self):
        snap = [dict(stadium_id="FB", date="2022-09-08", time_raw="19:45", home="Fenerbahçe", away="Dynamo Kyiv",
                     round_raw="Group stage", wikipedia_page="2022–23 Fenerbahçe S.K. season"),
                dict(stadium_id="GS", date="2020-09-03", time_raw="17:00(CET)", home="Galatasaray", away="Hatayspor",
                     round_raw="Friendly", wikipedia_page="2020–21 Galatasaray S.K. season")]
        ev = {e["stadium_id"]: e for e in build_events(snap)}
        self.assertEqual(ev["FB"]["start_local"], "2022-09-08 16:45:00")   # başlama -3 saat
        self.assertEqual(ev["FB"]["end_local"], "2022-09-08 23:45:00")     # başlama +4 saat
        self.assertEqual(ev["GS"]["start_local"], "2020-09-03 00:00:00")   # saat belirsiz: bütün gün
        self.assertEqual(ev["GS"]["end_local"], (datetime(2020, 9, 3) + timedelta(days=1)).isoformat(sep=" "))
        self.assertEqual(sum(e["stadium_id"] == "CITY" for e in build_events([])), 5)   # 5 maraton


if __name__ == "__main__":
    unittest.main()
