r"""
model_concerts.py - Stadyumların yakınındaki konserler ve trafik (final eki)

Çalıştırma (proje kökünden, .venv aktifken; önce model_h1.py ve ml_predict.py çalışmış olmalı):
    python src/model_concerts.py              # hepsi (5-10 dk)
    python src/model_concerts.py --skip-ml    # LightGBM kısmı olmadan (1-2 dk)

Neden?
  Maç dışında da stadyum çevresine kalabalık getiren olaylar var. En büyüğü Beşiktaş stadyumuna ~430 m uzaktaki
  KüçükÇiftlik Park konserleri. Konserler H1 sonucunu iki yönde bozabilir:
    (a) Bir KONTROL gününde konser varsa o günün hızı düşer; maç etkisi olduğundan KÜÇÜK görünür.
    (b) Bir MAÇ gününde konser de varsa düşüşün bir kısmı konserden gelir; maç etkisi BÜYÜK görünür.
  Ayrıca: konser bilgisi bir tahmin modeline eklenirse tahmin iyileşir mi?

Veri: data/external/concerts_setlistfm_2021_2025.csv (setlist.fm, 27.11.2026'da okundu: 242 kayıt, 186 gün).
  setlist.fm hayranların doldurduğu bir arşiv: her konser orada yok (özellikle ücretsiz belediye konserleri ve
  küçük konserler). Yani "konsersiz" sayılan bazı günlerde aslında konser olabilir. Bu, konser etkisini
  olduğundan küçük gösterir (sonuçlar alt sınır gibi okunmalı).

Mekan -> stadyum eşlemesi: mekanın geohash-6 hücresi bir stadyumun halka 0-2'sindeyse mekan o stadyuma bağlanır
  (collect_ibb.STADIUMS ve geo_utils.ring_cells ile otomatik hesaplanır; elle eşleme yok).

Analizler
  1) Konserin kendi etkisi: maçsız konser akşamları "sahte maç" gibi ele alınır (başlama 21:00 varsayımı) ve M1
     ile birebir aynı model kurulur: aynı hafta günü ±4 hafta kontrol günleri (Emre'nin control_days kuralları),
     aynı hücre x saat sabit etkileri, aynı hava/takvim değişkenleri. Pencereler: öncesi 18-20, sırası 21-22,
     sonrası 23-00. Ayrıca her konser akşamı için ayrı bir fark ve işaret testi (kaç akşam daha yavaş?).
  2) H1'in konserlere karşı sağlamlığı: (a) penceresi bir konser akşamına (18:00-00:59) denk gelen kontrol
     günlerini çıkar, (b) böyle maçları çıkar, (c) ikisi birden, (d) modele "konser akşamı" değişkeni ekle.
  3) Tahmin: ml_predict.py'deki "LightGBM + maç bilgisi" (ML-M) ile aynı model + konser özellikleri (ML-MK).
     İkisi de 3 farklı tohumla eğitilip tahminlerin ortalaması alınır (tek eğitimdeki rastgele oynama konser
     etkisi sanılmasın diye). İlk tohumla ML-M, ml_predictions.csv ile birebir aynı çıkmalı (kontrol edilir).
  4) Vaka incelemesi: aynı akşam hem maç hem konser olan günler.

Çıktılar: data/processed/konser_*.csv, reports/KONSER_RAPORU.md, reports/figures/konser_*.png
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest, wilcoxon

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import INTERIM, PROCESSED, ROOT  # noqa: E402
from collect_ibb import STADIUMS as STADIUM_XY  # noqa: E402
from geo_utils import encode, ring_cells  # noqa: E402

CONCERTS_CSV = ROOT / "data" / "external" / "concerts_setlistfm_2021_2025.csv"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
SEED = 20261127

# Mekan koordinatları (enlem, boylam) ve kaynakları. Wikidata P625 ve OpenStreetMap, 27.11.2026'da okundu.
VENUES = {
    "KCP": ("KüçükÇiftlik Park", 41.04294, 28.99300, "Wikidata Q6018925"),
    "HARBIYE": ("Harbiye Cemil Topuzlu Açıkhava Tiyatrosu", 41.04583, 28.99028, "Wikidata Q5058732"),
    "BJK_STADIUM": ("Beşiktaş stadyumu (konser)", *STADIUM_XY["BJK"], "collect_ibb.STADIUMS"),
    "UNIQ": ("UNIQ İstanbul", 41.10800, 29.00790, "OpenStreetMap (Nominatim)"),
    "VW_ARENA": ("Volkswagen Arena", 41.10902, 29.00781, "Wikidata Q24298851"),
    "VADI": ("Turkcell Vadi / Vadistanbul", 41.10750, 28.98750, "Wikidata Q119167095"),
}
GROUP = {"KCP": "KCP", "HARBIYE": "HARBIYE", "BJK_STADIUM": "BJK_STADIUM",
         "UNIQ": "MASLAK", "VW_ARENA": "MASLAK", "VADI": "MASLAK"}
GROUP_LABEL = {"KCP": "KüçükÇiftlik Park → Beşiktaş", "HARBIYE": "Harbiye Açıkhava → Beşiktaş",
               "BJK_STADIUM": "Stadyumun kendisinde konser → Beşiktaş",
               "MASLAK": "Maslak (UNIQ, VW Arena, Vadi) → Seyrantepe"}
# Konserin kendi etkisi hangi stadyumun halka 0-1 hücrelerinde ölçülüyor?
ANALYSES = [("KCP", "BJK"), ("HARBIYE", "BJK"), ("BJK_STADIUM", "BJK"), ("MASLAK", "GS")]
MAX_RING = 2
SHOW_HOUR = 21                      # konser başlama saati varsayımı (setlist.fm'de saat çoğunlukla yok)
EVENING_FROM, EVENING_TO = 18, 1    # konser akşamı: 18:00 .. ertesi gün 00:59 = 21:00 etrafında -3..+3 saat
CLABEL = {"pre": "Konser öncesi (18-20)", "during": "Konser sırası (21-22)", "post": "Konser sonrası (23-00)"}


# ---------------------------------------------------------------------------
# 1) Konser verisi ve mekan eşlemesi (veri dosyası gerektirmeyen saf fonksiyonlar: testler bunları kullanır)
# ---------------------------------------------------------------------------
def km(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def venue_links(max_ring: int = MAX_RING) -> pd.DataFrame:
    """Her mekan için: hangi stadyumun kaçıncı halkasında, stadyuma kaç km?"""
    rings = {s: ring_cells(encode(*xy, 6), max_ring) for s, xy in STADIUM_XY.items()}
    rows = []
    for v, (name, lat, lon, src) in VENUES.items():
        gh = encode(lat, lon, 6)
        for s, rc in rings.items():
            if gh in rc:
                rows.append(dict(venue_key=v, venue=name, group=GROUP[v], geohash=gh, stadium_id=s, ring=rc[gh],
                                 dist_km=round(km((lat, lon), STADIUM_XY[s]), 2), source=src))
    return pd.DataFrame(rows)


def load_concerts(path: Path = CONCERTS_CSV) -> pd.DataFrame:
    """Bir satır = bir mekanda bir konser günü (aynı gün aynı mekanda birden çok setlist = festival / çift konser)."""
    c = pd.read_csv(path, parse_dates=["date"])
    unknown = set(c.venue_key) - set(VENUES)
    if unknown:
        sys.exit(f"{path.name}: bilinmeyen mekan anahtarı {sorted(unknown)}")
    return (c.groupby(["venue_key", "date"])
             .agg(n_setlists=("url", "size"), artists=("artist", lambda s: "; ".join(dict.fromkeys(s))))
             .reset_index())


def evening_hours(day: pd.Timestamp) -> pd.DatetimeIndex:
    """Konser akşamının saat kutuları: 18:00 .. 00:00 (00:00 kutusu ertesi güne ait). Maçtaki -3..+3 penceresinin
    21:00 başlama için karşılığı."""
    day = pd.Timestamp(day).normalize()
    n = 24 - EVENING_FROM + EVENING_TO
    return pd.DatetimeIndex([day + pd.Timedelta(hours=EVENING_FROM + k) for k in range(n)])


def concert_hours(conc: pd.DataFrame, links: pd.DataFrame, shared: dict | None = None) -> pd.DataFrame:
    """Stadyum x saat tablosu: o saatte stadyumun halka 0-2'sindeki bir mekanda konser akşamı var mı?
    shared verilirse (BJK<->KAS) konser ortak hücreli komşu stadyuma da işlenir. Mekan komşunun kendi halka
    0-2'sinde değilse ring = 3 yazılır ("sadece ortak hücreler üzerinden")."""
    lk = conc.merge(links[["venue_key", "group", "stadium_id", "ring", "dist_km"]], on="venue_key")
    rows = []
    for r in lk.itertuples(index=False):
        targets = [(r.stadium_id, r.ring)]
        for nb in (shared or {}).get(r.stadium_id, set()):
            if not ((links.venue_key == r.venue_key) & (links.stadium_id == nb)).any():
                targets.append((nb, 3))
        for sid, ring in targets:
            for h in evening_hours(r.date):
                rows.append((sid, h, r.date, r.group, r.venue_key, ring, h.hour - SHOW_HOUR if h.hour >= 12
                             else h.hour + 24 - SHOW_HOUR))
    ch = pd.DataFrame(rows, columns=["stadium_id", "datetime_local", "concert_date", "group", "venue_key",
                                     "ring", "concert_rel"])
    # Aynı stadyum-saate iki konser düşerse en yakın halkadaki tutulur (ama hangi gruplar olduğu saklanır)
    groups = ch.groupby(["stadium_id", "datetime_local"]).group.agg(lambda s: "+".join(sorted(set(s))))
    ch = ch.sort_values("ring").drop_duplicates(["stadium_id", "datetime_local"]).drop(columns="group")
    return ch.merge(groups.rename("groups").reset_index(), on=["stadium_id", "datetime_local"])


def window_hit(stadium_id: str, hours, ch_set: set) -> bool:
    return any((stadium_id, h) in ch_set for h in hours)


def season_of(day: pd.Timestamp) -> str:
    y = day.year if day.month >= 8 else day.year - 1
    return f"{y}-{str(y + 1)[2:]}"


# ---------------------------------------------------------------------------
# 2) Konserin kendi etkisi (sahte maç olarak, M1 ile aynı model)
# ---------------------------------------------------------------------------
def concert_events(conc, links, group, stadium, inp, ch) -> tuple[pd.DataFrame, pd.DataFrame]:
    from model_h1 import SHARED, calendar_sets, ordinary_day, stadium_event_dates
    m = inp["matches"]
    known, hol = calendar_sets(inp)
    own = set(m.loc[m.stadium_id.isin({stadium} | SHARED.get(stadium, set())), "date"].dt.date)
    ev_dates = stadium_event_dates(inp["events"])
    vk = set(links.loc[(links.group == group) & (links.stadium_id == stadium), "venue_key"])
    days = conc[conc.venue_key.isin(vk)].groupby("date").agg(
        n_setlists=("n_setlists", "sum"), artists=("artists", "; ".join), venues=("venue_key", "+".join)).reset_index()
    # aynı akşam bu stadyuma bağlı BAŞKA bir mekan grubunda da konser var mı?
    other = ch[(ch.stadium_id == stadium) & ~ch.groups.eq(group)]
    other_days = set(other.concert_date)
    p = pd.DataFrame({"match_id": [f"K_{group}_{d:%Y%m%d}" for d in days.date], "stadium_id": stadium,
                      "kickoff_local": days.date + pd.Timedelta(hours=SHOW_HOUR), "date": days.date,
                      "overlap_same_day": 0, "is_derby": 0, "fans_allowed": 1,
                      "season": days.date.map(season_of), "n_setlists": days.n_setlists, "artists": days.artists,
                      "venues": days.venues})
    reason = p.apply(lambda r: ordinary_day(r, set(), hol, known, own), axis=1)
    reason[(reason == "") & p.date.isin(other_days)] = "other_venue_same_evening"
    reason[(reason == "") & p.apply(lambda r: (r.stadium_id, r.date) in ev_dates, axis=1)] = "stadium_event_day"
    audit = p[["match_id", "stadium_id", "date", "venues", "n_setlists", "artists"]].assign(group=group, reason=reason)
    return p[reason == ""].reset_index(drop=True), audit


def per_event_effects(x: pd.DataFrame) -> pd.DataFrame:
    """Her konser akşamı ve pencere için: log hız (konser günü) - log hız (kontrol günleri ortalaması),
    önce hücre x saat grubunda, sonra akşamın grupları üzerinden ortalama. % olarak."""
    g = x.groupby(["match_id", "geohash", "rel_hour", "window", "is_match"]).y.mean().unstack("is_match")
    g = (g[1] - g[0]).rename("dlog").reset_index()
    e = g.groupby(["match_id", "window"]).dlog.mean().reset_index()
    e["effect_pct"] = 100 * np.expm1(e.dlog)
    return e


def sign_summary(e: pd.DataFrame, rng: np.random.Generator, n_boot: int = 5000) -> pd.DataFrame:
    rows = []
    for w, g in e.groupby("window"):
        v = g.effect_pct.to_numpy()
        k = int((v < 0).sum())
        boot = [rng.choice(v, len(v)).mean() for _ in range(n_boot)] if len(v) > 1 else [np.nan]
        rows.append(dict(window=w, n_evenings=len(v), mean_pct=v.mean(), median_pct=np.median(v),
                         boot_low=np.quantile(boot, 0.025), boot_high=np.quantile(boot, 0.975),
                         share_slower=k / len(v),
                         sign_p_two_sided=binomtest(k, len(v), 0.5).pvalue if len(v) else np.nan))
    return pd.DataFrame(rows)


RULES = {
    "ayni": "Maçlarla aynı kural: herhangi bir stadyumda maç olan günler ve bütün konser günleri kontrol olamaz",
    "genis": "Geniş kural: sadece bu stadyumda (veya ortak hücreli komşusunda) maç olan günler ve bu stadyuma "
             "bağlı mekanlardaki konser günleri kontrol olamaz",
}


def blackout_dates(rule, inp, conc, links, stadium) -> set:
    from model_h1 import SHARED
    m = inp["matches"]
    if rule == "ayni":
        return set(m.date.dt.date) | set(conc.date.dt.date)
    own = set(m.loc[m.stadium_id.isin({stadium} | SHARED.get(stadium, set())), "date"].dt.date)
    vk = set(links.loc[links.stadium_id == stadium, "venue_key"])
    return own | set(conc.loc[conc.venue_key.isin(vk), "date"].dt.date)


def concert_effects(conc, links, inp, ch, rng):
    from model_h1 import (COVARIATES, coef_table, drop_event_controls, fit_fe, hour_dummies, match_weights,
                          prepare, run_window_model, select_pseudo_controls, stadium_event_dates,
                          summarize_scenario)
    ev_dates = stadium_event_dates(inp["events"])
    res_rows, hour_rows, ev_rows, sign_rows, audits = [], [], [], [], []
    for group, sid in ANALYSES:
        p, audit0 = concert_events(conc, links, group, sid, inp, ch)
        for rule in RULES:
            if p.empty:
                audits.append(audit0.assign(rule=rule, retained=0, n_controls=0))
                continue
            cd, sel = select_pseudo_controls(p, inp, blackout_dates(rule, inp, conc, links, sid))
            cd, _ = drop_event_controls(cd, p, ev_dates)
            audit = audit0.merge(sel[["match_id", "retained", "n_controls"]], on="match_id", how="left")
            audits.append(audit.assign(rule=rule))
            keep = p[p.match_id.isin(set(cd.match_id))]
            print(f"  {GROUP_LABEL[group]} ({rule}): {len(audit0)} konser akşamı, {len(p)} temiz, "
                  f"{keep.match_id.nunique()} tanesi kontrol günüyle eşleşti")
            if keep.empty:
                continue
            tag = dict(group=group, stadium_id=sid, rule=rule)
            x = prepare(keep, cd, inp)
            res, terms = run_window_model(x)
            res_rows.append(summarize_scenario(f"konser_{group}_{rule}", x, res, terms, alternative="two-sided")
                            .assign(**tag))
            e = per_event_effects(x).merge(keep[["match_id", "date", "venues", "artists"]], on="match_id")
            ev_rows.append(e.assign(**tag))
            sign_rows.append(sign_summary(e, rng).assign(**tag))
            xh = prepare(keep, cd, inp, rel_hours=range(-6, 7))
            hd = hour_dummies(xh)
            rh = fit_fe(xh, hd + list(COVARIATES), weights=match_weights(xh, "rel_hour"))
            th = coef_table(rh, hd)
            th["rel_hour"] = th.term.str.replace("MAC_h", "", regex=False).astype(int)
            th["clock_hour"] = (SHOW_HOUR + th.rel_hour) % 24
            hour_rows.append(th.assign(n_evenings=keep.match_id.nunique(), **tag))
    cat = lambda xs: pd.concat(xs, ignore_index=True) if xs else pd.DataFrame()  # noqa: E731
    return cat(res_rows), cat(hour_rows), cat(ev_rows), cat(sign_rows), cat(audits)


# ---------------------------------------------------------------------------
# 3) H1'in konserlere karşı sağlamlığı
# ---------------------------------------------------------------------------
def h1_robustness(inp, ch):
    from build_dataset import window_hours
    from model_h1 import (drop_event_controls, main_sample, prepare, run_window_model, stadium_effects,
                          stadium_event_dates, summarize_scenario, coef_table)
    m = inp["matches"]
    ids, _ = main_sample(inp)
    ev_dates = stadium_event_dates(inp["events"])
    controls, _ = drop_event_controls(inp["controls"], m, ev_dates)
    main_m = m[m.match_id.isin(ids)]
    ch_set = set(zip(ch.stadium_id, ch.datetime_local))

    # Maç pencereleri (-3..+3) bir konser akşamına değiyor mu?
    hit_match = main_m.apply(lambda r: window_hit(r.stadium_id, window_hours(r.kickoff_local), ch_set), axis=1)
    c = controls.merge(m[["match_id", "stadium_id", "kickoff_local"]], on="match_id", how="left")
    clock = c.kickoff_local - c.kickoff_local.dt.normalize()
    start = pd.to_datetime(c.control_date) + clock
    hit_ctrl = np.array([window_hit(s, window_hours(k), ch_set) for s, k in zip(c.stadium_id, start)], bool)
    controls_c = controls[~hit_ctrl].reset_index(drop=True)
    m_c = main_m[~hit_match.to_numpy()]
    info = dict(n_matches=len(main_m), n_matches_on_concert_evening=int(hit_match.sum()),
                n_controls=len(controls), n_controls_on_concert_evening=int(hit_ctrl.sum()),
                matches_on_concert_evening=main_m.loc[hit_match.to_numpy(), "match_id"].tolist())
    print(f"  H1 maçlarından {info['n_matches_on_concert_evening']} tanesi, kontrol günlerinin "
          f"{info['n_controls_on_concert_evening']} / {len(controls)} tanesi bir konser akşamına denk geliyor")

    rows, st_rows = [], []

    def run(name, mm, cc, extra=()):
        x = prepare(mm, cc, inp)
        if extra:
            x["concert_evening"] = [(s, h) in ch_set for s, h in zip(x.stadium_id, x.datetime_local)]
            x["concert_evening"] = x.concert_evening.astype(int)
        res, terms = run_window_model(x, extra=extra)
        t = summarize_scenario(name, x, res, terms)
        t["n_control_days"] = cc[cc.match_id.isin(set(mm.match_id))].shape[0]
        if extra:
            k = coef_table(res, list(extra))
            t["concert_coef_pct"] = float(k.effect_pct.iloc[0]) if len(k) else np.nan
            t["concert_coef_p"] = float(k.p_two_sided.iloc[0]) if len(k) else np.nan
        rows.append(t)
        if not extra:
            st_rows.append(stadium_effects(x.copy()).assign(scenario=name))
        return t

    base = run("M1_main", main_m, controls)
    run("R_konser_kontrol_cikar", main_m, controls_c)
    run("R_konser_mac_cikar", m_c, controls)
    run("R_konser_ikisi", m_c, controls_c)
    run("R_konser_degiskeni", main_m, controls, extra=("concert_evening",))

    # Kendi kendine kontrol: buradaki M1_main, model_h1.py'nin sonucuyla aynı olmalı
    f = PROCESSED / "model_h1_results.csv"
    if f.exists():
        ref = pd.read_csv(f)
        ref = ref[ref.scenario == "M1_main"].set_index("window").effect_pct
        diff = (base.set_index("window").effect_pct - ref).abs().max()
        info["m1_main_max_abs_diff_vs_model_h1"] = float(diff)
        print(f"  M1_main, model_h1_results.csv ile en büyük fark: {diff:.2e} puan "
              f"({'AYNI' if diff < 1e-6 else 'FARKLI: model_h1.py yeniden çalıştırılmalı'})")
    return pd.concat(rows, ignore_index=True), pd.concat(st_rows, ignore_index=True), info


# ---------------------------------------------------------------------------
# 4) Tahmin: LightGBM + maç bilgisi + konser bilgisi
# ---------------------------------------------------------------------------
CONCERT_FEATURES = ["concert_here", "concert_rel", "concert_ring"]


def add_concert_features(d: pd.DataFrame, ch: pd.DataFrame) -> pd.DataFrame:
    d = d.merge(ch[["stadium_id", "datetime_local", "concert_rel", "ring", "concert_date"]],
                on=["stadium_id", "datetime_local"], how="left")
    d["concert_here"] = d.concert_rel.notna().astype(int)
    d["concert_ring"] = d.ring.fillna(-1).astype(int)
    d["concert_rel"] = d.concert_rel.fillna(-99).astype(int)
    return d.drop(columns="ring")


def fit_lgb_seed(train: pd.DataFrame, feats: list[str], seed: int):
    """ml_predict.fit_lgb ile aynı (son %10 erken durdurma, sonra tüm eğitimle yeniden), sadece tohum farklı."""
    import lightgbm as lgb
    from ml_predict import LGB_PARAMS, N_ROUNDS
    params = dict(LGB_PARAMS, seed=seed)
    tr_ = train.sort_values("datetime_local")
    cut = tr_.datetime_local.quantile(0.9)
    a, b = tr_[tr_.datetime_local < cut], tr_[tr_.datetime_local >= cut]
    ds_a = lgb.Dataset(a[feats], a.speed, categorical_feature=["stadium"], free_raw_data=False)
    ds_b = lgb.Dataset(b[feats], b.speed, categorical_feature=["stadium"], reference=ds_a)
    bst = lgb.train(params, ds_a, N_ROUNDS, valid_sets=[ds_b], callbacks=[lgb.early_stopping(100, verbose=False)])
    n = max(bst.best_iteration, 100)
    return lgb.train(params, lgb.Dataset(tr_[feats], tr_.speed, categorical_feature=["stadium"]), n)


def ml_part(ch: pd.DataFrame, rng: np.random.Generator, n_seeds: int = 3):
    """ML-M ve ML-MK, n_seeds farklı tohumla eğitilir ve tahminlerin ortalaması alınır.
    Neden? Bir özellik eklemek LightGBM'in rastgele özellik/satır seçimini de değiştirir; tek bir eğitimde
    görülen küçük farklar konser bilgisinden değil bu rastgelelikten gelebilir. Birkaç tohumun ortalaması
    bu gürültüyü azaltır ve tohumlar arası fark "gürültü ne kadar?" sorusunu cevaplar.
    İlk tohum ml_predict.py'deki tohumdur: o tohumla ML-M, ml_predictions.csv ile aynı çıkmalı (kontrol edilir)."""
    from ml_predict import BASE_FEATURES, FOLDS, MATCH_FEATURES, SEED as ML_SEED, build_table, metrics
    print("  Tablo kuruluyor (ml_predict.build_table)...")
    d, _ = build_table()
    d = add_concert_features(d, ch)
    feat_sets = {"MLM": BASE_FEATURES + MATCH_FEATURES, "MLMK": BASE_FEATURES + MATCH_FEATURES + CONCERT_FEATURES}
    seeds = [ML_SEED + k for k in range(n_seeds)]
    out = []
    for name, t0, t1 in FOLDS:
        train = d[d.datetime_local < t0]
        test = d[(d.datetime_local >= t0) & (d.datetime_local < t1)].copy()
        for tag, feats in feat_sets.items():
            for k, sd in enumerate(seeds):
                test[f"pred_{tag}_s{k}"] = fit_lgb_seed(train, feats, sd).predict(test[feats])
            test[f"pred_{tag}"] = test[[f"pred_{tag}_s{k}" for k in range(n_seeds)]].mean(axis=1)
        test["fold"] = name
        out.append(test)
        print(f"  {name}: eğitim {len(train):,}, test {len(test):,} saat; eğitimdeki konser saati "
              f"{int(train.concert_here.sum()):,}, testteki {int(test.concert_here.sum()):,}")
    p = pd.concat(out, ignore_index=True)
    ref = PROCESSED / "ml_predictions.csv"
    repro = np.nan
    if ref.exists():
        r = pd.read_csv(ref, parse_dates=["datetime_local"], usecols=["datetime_local", "stadium_id", "fold", "pred_MLM"])
        q = p[["datetime_local", "stadium_id", "fold", "pred_MLM_s0"]].merge(r, on=["datetime_local", "stadium_id", "fold"])
        repro = float((q.pred_MLM_s0 - q.pred_MLM).abs().max()) if len(q) == len(p) else np.inf
        print(f"  ML-M (ilk tohum) ile ml_predictions.csv arasındaki en büyük fark: {repro:.2e} km/s")

    own = (p.match_here == 1) & (p.own_stadium == 1)
    near = (p.concert_here == 1) & (p.concert_ring <= 2)
    subsets = {"Tüm saatler": pd.Series(True, index=p.index),
               "Konser akşamı (18-00), maçsız": near & (p.match_here == 0),
               "Konser akşamı, mekan halka 0-1, maçsız": near & (p.concert_ring <= 1) & (p.match_here == 0),
               "Maç penceresi (-3..+3)": own & p.rel_hour.isin(list(range(-3, 4))),
               "Maç + konser aynı saatte": own & near,
               "Konsersiz, maçsız saatler": (p.concert_here == 0) & (p.match_here == 0)}
    labels = {"MLM": "LightGBM + maç bilgisi", "MLMK": "LightGBM + maç + konser bilgisi"}
    rows = []
    for sname, sel in subsets.items():
        if sel.sum() == 0:
            continue
        for tag, label in labels.items():
            per_seed = [metrics(p.loc[sel, "speed"], p.loc[sel, f"pred_{tag}_s{k}"])["MAE"] for k in range(n_seeds)]
            rows.append(dict(subset=sname, model=label, **metrics(p.loc[sel, "speed"], p.loc[sel, f"pred_{tag}"]),
                             MAE_seed_min=min(per_seed), MAE_seed_max=max(per_seed), n_seeds=n_seeds))
    met = pd.DataFrame(rows)
    met.attrs["repro_max_abs_diff"] = repro

    # Akşam bazında eşleştirilmiş karşılaştırma (maçsız konser akşamları)
    w = p[near & (p.match_here == 0)].copy()
    w["ae_M"], w["ae_MK"] = (w.pred_MLM - w.speed).abs(), (w.pred_MLMK - w.speed).abs()
    pe = (w.groupby(["stadium_id", "concert_date"]).agg(n_hours=("speed", "size"), mae_M=("ae_M", "mean"),
                                                        mae_MK=("ae_MK", "mean"), ring=("concert_ring", "min"))
            .reset_index())
    pe = pe[pe.n_hours >= 4]
    pe["gain"] = pe.mae_M - pe.mae_MK
    srows = []
    for gname, g in [("Tümü", pe)] + [(s, pe[pe.stadium_id == s]) for s in sorted(pe.stadium_id.unique())]:
        if len(g) < 5:
            continue
        boot = [rng.choice(g.gain.to_numpy(), len(g)).mean() for _ in range(5000)]
        srows.append(dict(group=gname, n_evenings=len(g), mae_M=g.mae_M.mean(), mae_MK=g.mae_MK.mean(),
                          gain_kmh=g.gain.mean(), gain_pct=100 * g.gain.mean() / g.mae_M.mean(),
                          gain_ci_low=np.quantile(boot, 0.025), gain_ci_high=np.quantile(boot, 0.975),
                          share_improved=(g.gain > 0).mean(),
                          wilcoxon_p_one_sided=wilcoxon(g.gain, alternative="greater").pvalue))
    return met, pe, pd.DataFrame(srows)


# ---------------------------------------------------------------------------
# 5) Vaka incelemesi: aynı akşam maç + konser
# ---------------------------------------------------------------------------
def case_study(inp, ch, conc):
    from build_dataset import window_hours
    m = inp["matches"]
    ch_set = set(zip(ch.stadium_id, ch.datetime_local))
    hit = m.apply(lambda r: window_hit(r.stadium_id, window_hours(r.kickoff_local), ch_set), axis=1)
    cs = m[hit.to_numpy()][["match_id", "stadium_id", "kickoff_local", "home_team", "away_team", "is_derby"]].copy()
    if cs.empty:
        return cs, pd.DataFrame()
    info = ch.drop_duplicates(["stadium_id", "concert_date"])
    cs["concert_date"] = cs.kickoff_local.dt.normalize()
    late = cs.kickoff_local.dt.hour < 3
    cs.loc[late, "concert_date"] -= pd.Timedelta(days=1)
    cs = cs.merge(info[["stadium_id", "concert_date", "groups", "ring"]], on=["stadium_id", "concert_date"], how="left")
    near = conc.merge(ch[["stadium_id", "venue_key"]].drop_duplicates(), on="venue_key")
    arts = near.groupby(["stadium_id", "date"]).artists.agg("; ".join)
    cs["artists"] = [arts.get((s, d), "") for s, d in zip(cs.stadium_id, cs.concert_date)]
    eff = pd.read_csv(PROCESSED / "match_effects.csv", dtype={"match_id": str})
    eff = eff[eff.ring_group == "r01"].pivot_table(index="match_id", columns="window", values="diff_pct")
    cs = cs.merge(eff.add_prefix("diff_pct_").reset_index(), on="match_id", how="left")
    a = inp["audit"].set_index("match_id")
    cs["in_h1_sample"] = cs.match_id.map(a.eligible_h1).fillna(0).astype(int)
    # Kıyas: aynı stadyumun konsersiz H1 maçlarının medyan farkı
    base = eff[eff.index.isin(set(a.index[a.eligible_h1 == 1]) - set(cs.match_id))]
    st = base.join(m.set_index("match_id").stadium_id).groupby("stadium_id").median().add_prefix("median_others_")
    cs = cs.merge(st.reset_index(), on="stadium_id", how="left")

    # Saatlik profil: maç günü hız / kontrol günleri ortalaması, saat saat
    sh = pd.read_parquet(INTERIM / "stadium_hourly.parquet", columns=["stadium_id", "datetime_local", "speed_r01"])
    sh = sh.set_index(["stadium_id", "datetime_local"]).speed_r01
    cdays = inp["controls"]
    prof = []
    for r in cs.itertuples(index=False):
        k0 = r.kickoff_local.floor("h")
        ctl = cdays.loc[cdays.match_id == r.match_id, "control_date"]
        for k in range(-6, 7):
            h = k0 + pd.Timedelta(hours=k)
            v = sh.get((r.stadium_id, h), np.nan)
            cv = [sh.get((r.stadium_id, pd.Timestamp(c) + (h - k0.normalize())), np.nan) for c in ctl]
            cm = np.nanmean(cv) if len(cv) and not np.all(np.isnan(cv)) else np.nan
            prof.append(dict(match_id=r.match_id, stadium_id=r.stadium_id, rel_hour=k, datetime_local=h,
                             speed=v, control_mean=cm, n_controls=len(ctl),
                             diff_pct=100 * (v / cm - 1) if cm and not np.isnan(cm) else np.nan))
    return cs, pd.DataFrame(prof)


# ---------------------------------------------------------------------------
# 6) Şekiller ve rapor
# ---------------------------------------------------------------------------
def tr(v, nd=1):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    return f"{v:.{nd}f}".replace(".", ",")


def pf(p):
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "–"
    return "<0,0001" if p < 1e-4 else tr(p, 4)


def make_figures(hours, prof, cs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from report_model_h1 import BLUE, GRID, INK, INK2, ORANGE
    FIGURES.mkdir(parents=True, exist_ok=True)
    files = []
    if not hours.empty:
        groups = [g for g, _ in ANALYSES if g in set(hours.group)]
        fig, axes = plt.subplots(1, len(groups), figsize=(3.3 * len(groups), 3.0), sharey=True)
        axes = np.atleast_1d(axes)
        for ax, g in zip(axes, groups):
            ax.axhline(0, color=INK2, lw=0.8)
            ax.axvspan(-0.5, 1.5, color=GRID, alpha=0.6, lw=0)
            ns = []
            for rule, color, ls in [("ayni", BLUE, "-"), ("genis", ORANGE, "--")]:
                h = hours[(hours.group == g) & (hours.rule == rule)].sort_values("rel_hour")
                if h.empty:
                    continue
                if rule == "ayni":
                    ax.fill_between(h.rel_hour, h.effect_pct_low, h.effect_pct_high, color=color, alpha=0.18, lw=0)
                ax.plot(h.rel_hour, h.effect_pct, color=color, lw=1.6, ls=ls, marker="o", ms=2.5,
                        label="maçlarla aynı kural" if rule == "ayni" else "geniş kural")
                ns.append(str(int(h.n_evenings.iloc[0])))
            ax.set_xticks(range(-6, 7, 2))
            ax.set_xticklabels([f"{(SHOW_HOUR + k) % 24:02d}" for k in range(-6, 7, 2)])
            ax.set_title(f"{GROUP_LABEL[g]}\n(n = {' / '.join(ns)} akşam)", fontsize=8.5, color=INK)
            ax.set_xlabel("Saat (konser 21:00 varsayımı)", fontsize=8)
            ax.tick_params(labelsize=7.5)
            for s in ("top", "right"):
                ax.spines[s].set_visible(False)
        axes[0].set_ylabel("Hız farkı (%), %95 GA", fontsize=8)
        axes[0].legend(fontsize=7, frameon=False, loc="lower left")
        fig.tight_layout()
        f = FIGURES / "konser_saatlik.png"
        fig.savefig(f, dpi=200)
        fig.savefig(f.with_suffix(".pdf"))
        plt.close(fig)
        files.append(f.name)
    if not prof.empty:
        ids = cs.sort_values("kickoff_local").match_id.tolist()
        n = len(ids)
        cols = min(4, n)
        rows_ = math.ceil(n / cols)
        fig, axes = plt.subplots(rows_, cols, figsize=(3.0 * cols, 2.4 * rows_), sharey=True, squeeze=False)
        for ax, mid in zip(axes.flat, ids):
            r = cs[cs.match_id == mid].iloc[0]
            q = prof[prof.match_id == mid]
            ax.axhline(0, color=INK2, lw=0.8)
            ax.plot(q.rel_hour, q.diff_pct, color=ORANGE, lw=1.6, marker="o", ms=2.5)
            show_rel = (SHOW_HOUR - r.kickoff_local.hour) % 24
            if show_rel > 12:
                show_rel -= 24
            ax.axvline(0, color=INK, lw=0.8, ls="--")
            if -6 <= show_rel <= 6:
                ax.axvline(show_rel, color=BLUE, lw=0.8, ls=":")
            ax.set_title(f"{r.stadium_id} {r.kickoff_local:%d.%m.%Y %H:%M}\n{r.home_team}–{r.away_team}",
                         fontsize=7.5, color=INK)
            ax.tick_params(labelsize=7)
            for s in ("top", "right"):
                ax.spines[s].set_visible(False)
        for ax in list(axes.flat)[n:]:
            ax.set_visible(False)
        for ax in axes[:, 0]:
            ax.set_ylabel("Kontrol günlerine göre %", fontsize=7.5)
        for ax in axes[-1, :]:
            ax.set_xlabel("Başlamaya göre saat (kesikli: maç, noktalı: 21:00)", fontsize=7)
        fig.tight_layout()
        f = FIGURES / "konser_vaka.png"
        fig.savefig(f, dpi=200)
        fig.savefig(f.with_suffix(".pdf"))
        plt.close(fig)
        files.append(f.name)
    return files


def write_report(links, effects, signs, audit, rob, rob_st, info, ml=None, ml_sum=None, cs=None, figs=()):
    L = ["# Konserler ve stadyum çevresi trafiği", "",
         "*`src/model_concerts.py` tarafından üretildi. Sayıların hepsi `data/processed/konser_*.csv` dosyalarında.*", "",
         "## Veri", "",
         f"- Konser listesi: setlist.fm (27.11.2026'da okundu), `data/external/{CONCERTS_CSV.name}`. "
         "setlist.fm hayranların doldurduğu bir arşiv; ücretsiz belediye konserleri ve küçük konserler çoğunlukla "
         "eksik. Bu yüzden \"konsersiz\" sayılan bazı akşamlarda aslında konser olabilir: konser etkileri alt sınır "
         "gibi okunmalı.",
         "- Konser saati setlist.fm'de çoğunlukla yok; başlama 21:00 kabul edildi. Konser akşamı = 18:00-00:59 "
         "(maçtaki -3..+3 penceresinin 21:00 için karşılığı).",
         "- Mekan, geohash-6 hücresi bir stadyumun halka 0-2'sindeyse o stadyuma bağlandı:", "",
         "| Mekan | Hücre | Stadyum | Halka | Uzaklık (km) | Koordinat kaynağı |", "|---|---|---|---|---|---|"]
    for r in links.itertuples(index=False):
        L.append(f"| {r.venue} | `{r.geohash}` | {r.stadium_id} | {r.ring} | {tr(r.dist_km, 2)} | {r.source} |")
    L += ["", "Fenerbahçe, Başakşehir ve Kasımpaşa'nın halka 0-1'inde setlist.fm'de kaydı olan büyük bir konser mekanı yok.", ""]

    L += ["## 1. Konserin kendi etkisi (maçsız konser akşamları)", "",
          "Maçsız konser akşamları sahte maç gibi ele alındı ve M1 ile aynı model kuruldu (aynı hafta günü ±4 hafta "
          "kontrol günleri, hücre x saat sabit etkileri, hava ve takvim değişkenleri). Etki, stadyumun halka 0-1 "
          "hücrelerinde ölçülüyor. p değerleri iki yönlü, Holm düzeltmeli (her mekan grubunda 3 pencere).", ""]
    if not audit.empty:
        a = audit[audit.rule == "ayni"].groupby(["group", "reason"]).size().unstack(fill_value=0)
        L += ["Konser akşamlarının ayıklanması (`reason` boş = temiz):", "", "| Grup | " +
              " | ".join(c if c else "temiz" for c in a.columns) + " |", "|---" * (len(a.columns) + 1) + "|"]
        for g, r in a.iterrows():
            L.append(f"| {GROUP_LABEL[g]} | " + " | ".join(str(v) for v in r.values) + " |")
        L.append("")
    if not audit.empty:
        L += ["Temiz akşamlardan kaçı kontrol günüyle eşleşti (en az 3 kontrol günü gerekiyor):", ""]
        for rule, label in RULES.items():
            q = audit[(audit.rule == rule) & (audit.reason == "")]
            k = q.groupby("group").retained.sum()
            L.append(f"- **{label}:** " + ", ".join(f"{GROUP_LABEL[g]} {int(k.get(g, 0))}/{int((q.group == g).sum())}"
                                                  for g, _ in ANALYSES))
        L += ["", "Ana sonuç maçlarla aynı kuraldır. Bu kural hafta sonu akşamlarının çoğunu (bir stadyumda maç "
              "olduğu için) dışarıda bıraktığı için örneklem küçülüyor; geniş kural daha çok akşamı tutuyor ama "
              "kontrol günlerinde başka bir stadyumda maç olabiliyor.", ""]
    if not effects.empty:
        L += ["| Mekan grubu | Kural | Pencere | Akşam | Etki % [%95 GA] | Holm p | Daha yavaş akşam payı | İşaret testi p |",
              "|---|---|---|---|---|---|---|---|"]
        for r in effects.itertuples(index=False):
            s = signs[(signs.group == r.group) & (signs.window == r.window) & (signs.rule == r.rule)]
            s = s.iloc[0] if len(s) else None
            L.append(f"| {GROUP_LABEL[r.group]} | {'aynı' if r.rule == 'ayni' else 'geniş'} | {CLABEL[r.window]} | {r.n_matches} | {tr(r.effect_pct)} "
                     f"[{tr(r.effect_pct_low)}; {tr(r.effect_pct_high)}] | {pf(r.p_holm)} | "
                     f"{'–' if s is None else '%' + tr(100 * s.share_slower, 0)} | "
                     f"{'–' if s is None else pf(s.sign_p_two_sided)} |")
        L.append("")
    if "konser_saatlik.png" in figs:
        L += ["![Konser akşamları, saat saat](figures/konser_saatlik.png)", ""]

    L += ["## 2. H1 sonucu konserlere karşı sağlam mı?", "",
          f"- H1 örneklemindeki {info['n_matches']} maçtan **{info['n_matches_on_concert_evening']}** tanesinin "
          "penceresi (-3..+3) bir konser akşamına değiyor.",
          f"- {info['n_controls']} kontrol gününden **{info['n_controls_on_concert_evening']}** tanesinin penceresi "
          "bir konser akşamına değiyor.", ""]
    if "m1_main_max_abs_diff_vs_model_h1" in info:
        L += [f"Kontrol: buradaki M1_main, `model_h1.py` sonucuyla en fazla {info['m1_main_max_abs_diff_vs_model_h1']:.1e} "
              "puan farklı (aynı model).", ""]
    L += ["| Senaryo | Pencere | Maç | Etki % [%95 GA] | Holm p (tek yönlü) |", "|---|---|---|---|---|"]
    names = {"M1_main": "M1 (ana sonuç)", "R_konser_kontrol_cikar": "Konserli kontrol günleri çıkarıldı",
             "R_konser_mac_cikar": "Konserli maçlar çıkarıldı", "R_konser_ikisi": "İkisi birden",
             "R_konser_degiskeni": "Modele \"konser akşamı\" değişkeni eklendi"}
    for r in rob.itertuples(index=False):
        L.append(f"| {names.get(r.scenario, r.scenario)} | {r.window} | {r.n_matches} | {tr(r.effect_pct, 2)} "
                 f"[{tr(r.effect_pct_low, 2)}; {tr(r.effect_pct_high, 2)}] | {pf(r.p_holm)} |")
    k = rob[rob.scenario == "R_konser_degiskeni"]
    if len(k) and "concert_coef_pct" in k:
        L += ["", f"\"Konser akşamı\" değişkeninin kendi katsayısı: {tr(k.concert_coef_pct.iloc[0], 2)}% "
              f"(iki yönlü p = {pf(k.concert_coef_p.iloc[0])})."]
    L += ["", "Stadyum bazında (maç sonrası penceresi, %):", "", "| Stadyum | " +
          " | ".join(names[s] for s in rob_st.scenario.unique()) + " |", "|---" * (rob_st.scenario.nunique() + 1) + "|"]
    for s in rob_st.stadium_id.unique():
        cells = []
        for sc in rob_st.scenario.unique():
            q = rob_st[(rob_st.stadium_id == s) & (rob_st.scenario == sc) & (rob_st.window == "post")]
            cells.append(f"{tr(q.effect_pct.iloc[0], 2)} (n={int(q.n_matches.iloc[0])})" if len(q) else "–")
        L.append(f"| {s} | " + " | ".join(cells) + " |")
    L.append("")

    if ml is not None and not ml.empty:
        rp = info.get("ml_mlm_repro_max_abs_diff")
        L += ["## 3. Konser bilgisi tahmini iyileştiriyor mu? (LightGBM)", "",
              "ML-M = `ml_predict.py`'deki LightGBM + maç bilgisi. ML-MK = aynı model + konser özellikleri "
              "(`concert_here`, `concert_rel` = 21:00'e göre saat, `concert_ring`). Aynı iki test yılı (2023; "
              f"2024-01..2025-01), aynı ayarlar ve erken durdurma kuralı. İkisi de {int(ml.n_seeds.iloc[0])} farklı "
              "tohumla eğitildi; tablo tohumların ortalama tahminini, parantez tek tohumların en iyi ve en kötü "
              "MAE'sini gösteriyor (rastgelelikten gelen oynama bu aralık kadar). Tohumların ortalaması tek tohumların "
              "hepsinden biraz iyi çıkabilir (küçük bir topluluk etkisi); iki model de aynı şekilde ortalandığı için "
              "karşılaştırma adil."
              + ("" if rp is None or (isinstance(rp, float) and np.isnan(rp)) else
                 f" Kontrol: ilk tohumla ML-M, `ml_predictions.csv` ile en fazla {rp:.1e} km/s farklı."), "",
              "| Alt küme | Model | Saat | MAE [tek tohum aralığı] | RMSE | Yanlılık |", "|---|---|---|---|---|---|"]
        for r in ml.itertuples(index=False):
            L.append(f"| {r.subset} | {r.model} | {r.n:,} | {tr(r.MAE, 3)} [{tr(r.MAE_seed_min, 3)}; "
                     f"{tr(r.MAE_seed_max, 3)}] | {tr(r.RMSE, 3)} | {tr(r.bias, 2)} |")
        if ml_sum is not None and not ml_sum.empty:
            L += ["", "Konser akşamı bazında (maçsız akşamlar, en az 4 saat):", "",
                  "| Grup | Akşam | MAE ML-M | MAE ML-MK | Kazanç km/s [%95 GA] | Kazanç % | İyileşen akşam | Wilcoxon p |",
                  "|---|---|---|---|---|---|---|---|"]
            for r in ml_sum.itertuples(index=False):
                L.append(f"| {r.group} | {r.n_evenings} | {tr(r.mae_M, 3)} | {tr(r.mae_MK, 3)} | {tr(r.gain_kmh, 3)} "
                         f"[{tr(r.gain_ci_low, 3)}; {tr(r.gain_ci_high, 3)}] | {tr(r.gain_pct)} | "
                         f"%{tr(100 * r.share_improved, 0)} | {pf(r.wilcoxon_p_one_sided)} |")
        L.append("")

    if cs is not None and not cs.empty:
        L += ["## 4. Vaka incelemesi: aynı akşam maç + konser", "",
              "| Maç | Başlama | Konser (mekan, sanatçı) | H1 örneklemi | Faz 1 fark % (öncesi / sırası / sonrası) | "
              "Aynı stadyumun diğer maçları, medyan % (sonrası) |", "|---|---|---|---|---|---|"]
        for r in cs.sort_values("kickoff_local").itertuples(index=False):
            L.append(f"| {r.stadium_id}: {r.home_team}–{r.away_team}{' (derbi)' if r.is_derby == 1 else ''} | "
                     f"{r.kickoff_local:%d.%m.%Y %H:%M} | {r.groups}: {r.artists} | {'evet' if r.in_h1_sample else 'hayır'} | "
                     f"{tr(getattr(r, 'diff_pct_pre', np.nan))} / {tr(getattr(r, 'diff_pct_during', np.nan))} / "
                     f"{tr(getattr(r, 'diff_pct_post', np.nan))} | {tr(getattr(r, 'median_others_post', np.nan))} |")
        L.append("")
        if "konser_vaka.png" in figs:
            L += ["![Maç + konser akşamları](figures/konser_vaka.png)", ""]

    L += ["## Sınırlılıklar", "",
          "- setlist.fm eksik: ücretsiz belediye konserleri, festivaller ve küçük konserler büyük ölçüde yok. "
          "İBB'nin açık veri portalında konser/etkinlik takvimi bulunmuyor.",
          "- Konser saati bilinmiyor (21:00 varsayımı); seyirci sayısı bilinmiyor.",
          "- Mekanlar halka 1-2'de; etkiyi stadyumun halka 0-1 hücrelerinde ölçüyoruz, yani mekanın tam çevresini "
          "değil, maç analiziyle aynı alanı.", ""]
    (REPORTS / "KONSER_RAPORU.md").write_text("\n".join(L), encoding="utf-8")


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip-ml", action="store_true", help="LightGBM kısmını atla")
    ap.add_argument("--seeds", type=int, default=3, help="LightGBM kaç farklı tohumla eğitilsin (varsayılan 3)")
    args = ap.parse_args()
    from model_h1 import SHARED, load_inputs
    rng = np.random.default_rng(SEED)

    links = venue_links()
    conc = load_concerts()
    ch = concert_hours(conc, links, SHARED)
    print("Mekan -> stadyum eşlemesi:")
    print(links[["venue_key", "geohash", "stadium_id", "ring", "dist_km"]].to_string(index=False))
    print(f"Konser: {conc.date.nunique()} gün, {len(conc)} mekan-gün; stadyum x konser saati: {len(ch):,}")

    inp = load_inputs()
    print("\n1) Konserin kendi etkisi")
    effects, hours, per_ev, signs, audit = concert_effects(conc, links, inp, ch, rng)
    if not effects.empty:
        print(effects[["group", "window", "n_matches", "effect_pct", "effect_pct_low", "effect_pct_high", "p_holm"]]
              .round(3).to_string(index=False))
    print("\n2) H1 sağlamlığı")
    rob, rob_st, info = h1_robustness(inp, ch)
    print(rob[["scenario", "window", "n_matches", "effect_pct", "effect_pct_low", "effect_pct_high"]]
          .round(3).to_string(index=False))
    print("\n4) Vaka incelemesi")
    cs, prof = case_study(inp, ch, conc)
    print(f"  penceresi bir konser akşamına değen maç: {len(cs)}")

    ml = pe = ml_sum = None
    if not args.skip_ml:
        print("\n3) LightGBM + konser bilgisi")
        ml, pe, ml_sum = ml_part(ch, rng, args.seeds)
        info["ml_mlm_repro_max_abs_diff"] = ml.attrs.get("repro_max_abs_diff")
        print(ml.pivot(index="subset", columns="model", values="MAE").round(3).to_string())
        if not ml_sum.empty:
            print(ml_sum.round(4).to_string(index=False))

    PROCESSED.mkdir(parents=True, exist_ok=True)
    links.to_csv(PROCESSED / "konser_mekanlar.csv", index=False)
    audit.to_csv(PROCESSED / "konser_aksamlar_audit.csv", index=False)
    effects.to_csv(PROCESSED / "konser_etki.csv", index=False)
    hours.to_csv(PROCESSED / "konser_saatlik.csv", index=False)
    per_ev.to_csv(PROCESSED / "konser_aksam_etkileri.csv", index=False)
    signs.to_csv(PROCESSED / "konser_isaret_testi.csv", index=False)
    rob.to_csv(PROCESSED / "konser_h1_saglamlik.csv", index=False)
    rob_st.to_csv(PROCESSED / "konser_h1_stadyum.csv", index=False)
    cs.to_csv(PROCESSED / "konser_vaka.csv", index=False)
    prof.to_csv(PROCESSED / "konser_vaka_saatlik.csv", index=False)
    if ml is not None:
        ml.to_csv(PROCESSED / "konser_ml_metrikler.csv", index=False)
        pe.to_csv(PROCESSED / "konser_ml_aksamlar.csv", index=False)
        ml_sum.to_csv(PROCESSED / "konser_ml_ozet.csv", index=False)
    (PROCESSED / "konser_manifest.json").write_text(json.dumps(
        dict(info, n_concert_days=int(conc.date.nunique()), show_hour=SHOW_HOUR,
             evening=f"{EVENING_FROM:02d}:00-{EVENING_TO:02d}:00", venues=VENUES), indent=2, ensure_ascii=False,
        default=str), encoding="utf-8")
    figs = make_figures(hours, prof, cs)
    write_report(links, effects, signs, audit, rob, rob_st, info, ml, ml_sum, cs, figs)
    print("\nBitti. Rapor: reports/KONSER_RAPORU.md")


if __name__ == "__main__":
    main()
