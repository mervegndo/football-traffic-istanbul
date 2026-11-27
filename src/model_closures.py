r"""
model_closures.py - İBB yol kapama duyuruları (UYM) ve maç etkisi (final eki)

Çalıştırma (proje kökünden, .venv aktifken; önce model_h1.py çalışmış olmalı):
    python src/model_closures.py              # 2-4 dk

Neden?
  1) Mekanizma: Büyük maçlarda stadyum çevresindeki yollar kapatılıyor (ör. Beşiktaş maçlarında Dolmabahçe
     Tüneli iki yönde). Bu, maç çevresindeki yavaşlamanın nedenlerinden biri olabilir. Hangi stadyumda, kaç maçta,
     hangi yollar, başlamadan kaç saat önce?
  2) Kirlilik: Maç dışı bir kapama (maraton, miting, tören, konser, bakım) bir KONTROL gününe denk gelirse o günün
     hızı düşer ve maç etkisi olduğundan KÜÇÜK görünür; bir MAÇ gününe denk gelirse etki BÜYÜK görünür. Ayrıca
     UYM, events.csv'de olmayan futbol günlerini de gösteriyor (Avrupa kupası, başka takımların bu stadyumdaki
     maçları, açık antrenman).

Veri: data/external/uym_duyurular_2020_2025.csv
  İBB Açık Veri Portalı, "Ulaşım Yönetim Merkezi Trafik Duyuruları Verisi" (kaynak 1c043914-8a76-4793-bae9-c60a68c7d389),
  27.11.2026'da portalın datastore API'si ile okundu. Alınan kayıtlar: 5 duyuru türü (Yolun Trafiğe Kapanması,
  Etkinlik, Kontrollü Kapama (Protokol), Haber, Diğer), başlangıcı 01.07.2020-31.01.2025 arasında ve 5 stadyumdan
  birine en çok 4 km uzakta olanlar: 825 duyuru. Başlıkların ilk 140 karakteri saklandı. Kaza, araç arızası ve
  rutin bakım türleri (on binlerce kayıt) alınmadı. Yeniden indirmek için: python src/collect_uym.py

Kurallar (hepsi aşağıdaki saf fonksiyonlarda; testler tests/test_closures.py)
  - Kategori, başlıktaki kelimelere göre (Türkçe küçük harfe çevrilerek): M maç/futbol, K konser, E etkinlik
    (maraton, miting, tören, protokol...; duyuru türü "Etkinlik" veya "Kontrollü Kapama" ise de E), B bakım/onarım/
    yapım, X Haliç köprülerinin gece deniz trafiğine açılması (00:30-04:30; senaryolarda kullanılmaz), D sebep
    yazmıyor.
  - Konum: duyurunun koordinatının geohash-6 hücresi bir stadyumun halka 0-2'sindeyse duyuru o stadyuma yakındır
    (konser ekindeki mekan kuralıyla aynı).
  - Saat aralığı: başlıkta "02:30-03:30" gibi bir saat aralığı varsa o kullanılır. Yoksa duyurunun başlangıç-bitiş
    aralığı; aralık 12 saatten uzunsa (çoğu önceden yapılan duyuru) son 12 saati; bitiş yoksa veya aralık 96 saati
    geçiyorsa başlangıçtan itibaren 6 saat.
  - Maç kapaması -> maç: başlıkta stadyum adı varsa o stadyum, yoksa en yakın stadyum. Duyuru o stadyumdaki bir iç
    saha maçının başlamasından en çok 24 saat önce ile 6 saat sonra arasında başlamışsa o maça bağlanır.

Analizler
  1) Mekanizma (keşifsel): kapama duyurusu olan maç payı (stadyum x sezon), duyurunun başlamaya göre zamanı,
     kapanan yollar; kapama duyurusu olan maçlarla olmayanların etkisi (aynı stadyum ve sezon içinde, maç başına).
  2) H1 sağlamlığı (M1 ile aynı model):
       R_kapama_futbol   : maçlarımıza bağlanmayan futbol kapamaları olan günler de "etkinlik günü" sayılır
       R_kapama_etkinlik : + penceresi maç dışı bir etkinlik/konser kapamasına (E, K) değen kontrol günleri ve maçlar
       R_kapama_tum      : + kontrol günlerinde her türlü maç dışı kapama (E, K, B, D); maç günlerinde sadece
                           sebebi açıkça yazan maç dışı kapamalar (E, K, B), çünkü sebep yazmayan bir kapama maçın
                           kendisi için olabilir
       R_kapama_konser   : R_kapama_tum + konser akşamları (model_concerts.py ile aynı konser listesi)

Çıktılar: data/processed/kapama_*.csv, reports/KAPAMA_RAPORU.md, reports/figures/kapama_mekanizma.png
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import INTERIM, PROCESSED, ROOT  # noqa: E402
from collect_ibb import STADIUMS as STADIUM_XY  # noqa: E402
from geo_utils import encode, ring_cells  # noqa: E402

UYM_CSV = ROOT / "data" / "external" / "uym_duyurular_2020_2025.csv"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
MAX_RING = 2
LINK_FROM_H, LINK_TO_H = -24, 6     # maç kapaması, başlamadan en çok 24 saat önce .. 6 saat sonra başlamış olmalı
LONG_H, MAX_H, FALLBACK_H = 12, 96, 6
WINDOW_LABEL = {"pre": "Maç öncesi (-3..-1)", "during": "Maç sırası (0..+1)", "post": "Maç sonrası (+2..+3)"}

CATEGORY_LABEL = {
    "M": "Maç / futbol",
    "K": "Konser",
    "E": "Etkinlik (maraton, miting, tören, protokol...)",
    "B": "Bakım, onarım, yapım",
    "X": "Köprü açma (Haliç köprüleri gece deniz trafiğine açılıyor)",
    "D": "Sebep yazmıyor / diğer",
}
EVENT_TYPES = {"Etkinlik (Geçit, koşu, miting vb.)", "Kontrollü Kapama (Protokol)"}

# Başlıkta geçen stadyum adları (eski ve yeni sponsor adlarıyla)
STADIUM_NAMES = {
    "BJK": r"vodafone park|tüpraş stad|beşiktaş (park |tüpraş )?stad",
    "FB": r"saracoğlu|saraçoğlu|ülker (fenerbahçe )?stad|fenerbahçe stad",
    "GS": r"nef stad|rams park|türk telekom stad|ali sami yen|galatasaray stad",
    "IBFK": r"fatih terim stad|başakşehir stad",
    "KAS": r"recep tayyip erdoğan stad|kasımpaşa stad",
}
# \bmaç(?!ka): "Maçka" (Beşiktaş'ta bir semt) maç sayılmasın
KW_MATCH = r"müsabaka|musabaka|futbol|antrenman|derbi|\bmaç(?!ka)"
# Başlıkta sadece stadyum adı veya "stadyum çevresi" geçiyorsa: etkinlik/tören/kutlama değilse maç sayılır
KW_STADIUM_AREA = r"stad[a-zçğıöşü]* çevres|stat çevres"
KW_NOT_MATCH = r"etkinli|tören|kutlama"
# Dikkat edilen tuzaklar: "yaşanmaktadır" içinde "anma", "hava koşulları" içinde "koşu", "alt geçit" içinde
# "geçit", "Cumhuriyet Caddesi" içinde "cumhuriyet", "emniyet şeridi" içinde "emniyet" geçiyor.
KW_EVENT = (r"miting|yürüyüş|\bkoşu(?!l)|maraton|bayram|kutlama|tören|\banma\b|etkinli|zirve|cenaze|bisiklet|"
            r"1 mayıs|gösteri(?!l)|festival|otomobilsiz|ziyaret|nevruz|geçit töreni|resmi geçit|yılbaşı|protokol|"
            r"güvenlik önlem|konvoy|triatlon|yarış")
KW_WORKS = r"bakım|onarım|çalışma|yapım|altyapı|alt yapı|asfalt|imalat|kazı"
# Haliç köprüleri (Atatürk, Yeni Galata) gemiler geçsin diye gece 00:30-04:30 arasında kaldırılıyor: yol kapanıyor ama
# maç pencerelerine (en geç 01:00) denk gelmiyor. Bu yüzden ayrı tutulur ve senaryolarda kullanılmaz.
KW_BRIDGE_LIFT = r"deniz trafiğ"
CLOCK = re.compile(r"(?<!\d)([01]?\d|2[0-3])[:.]([0-5]\d)\s*(?:-|–|ile)\s*([01]?\d|2[0-3])[:.]([0-5]\d)(?!\d)")


# ---------------------------------------------------------------------------
# 1) Saf fonksiyonlar (veri dosyası gerektirmez; testler bunları kullanır)
# ---------------------------------------------------------------------------
def tr_lower(s) -> str:
    """Türkçe küçük harf: Python'un lower() fonksiyonu 'I'yı 'i' yapar, 'İ'yi de 'i̇' (noktalı) yapar."""
    return str(s).replace("I", "ı").replace("İ", "i").lower()


def title_stadiums(title) -> list[str]:
    t = tr_lower(title)
    return [s for s, pat in STADIUM_NAMES.items() if re.search(pat, t)]


def category(type_desc: str, title) -> str:
    t = tr_lower(title)
    if "konser" in t:
        return "K"
    if re.search(KW_MATCH, t):
        return "M"
    if (title_stadiums(t) or re.search(KW_STADIUM_AREA, t)) and not re.search(KW_NOT_MATCH, t):
        return "M"
    if re.search(KW_BRIDGE_LIFT, t):
        return "X"
    if type_desc in EVENT_TYPES or re.search(KW_EVENT, t):
        return "E"
    if re.search(KW_WORKS, t):
        return "B"
    return "D"


def closure_intervals(start: pd.Timestamp, end, title) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Kapamanın gerçekte sürdüğü saat aralık(lar)ı. Kurallar dosyanın başında.
    Örnek: 18.01 17:03'te yapılan, 19.01 03:30'da biten "Galata Köprüsü 19.01.2021 tarihinde 02:30-03:30 saatleri
    arasında" duyurusu -> 19.01 02:30-03:30 (duyuru 17:03'te başlıyor ama kapama gece). Saat aralığı duyurunun
    sürdüğü birden çok güne uyuyorsa son gün alınır (önceden yapılan duyurularda kapama son gündedir)."""
    start = pd.Timestamp(start)
    end = pd.Timestamp(end) if end is not None and not pd.isna(end) else None
    out = []
    for h1, m1, h2, m2 in CLOCK.findall(str(title)):
        t1 = pd.Timedelta(hours=int(h1), minutes=int(m1))
        t2 = pd.Timedelta(hours=int(h2), minutes=int(m2))
        cands = []
        for k in range(8):
            day = start.normalize() + pd.Timedelta(days=k)
            a = day + t1
            b = day + t2 + (pd.Timedelta(days=1) if t2 <= t1 else pd.Timedelta(0))
            if end is not None and a > end:
                break
            if a >= start - pd.Timedelta(hours=2):
                cands.append((a, b))
                if end is None:
                    break
        if cands:   # önceden yapılan duyuru: kapama, duyuru süresinin SON gününde (bitiş yoksa ilk uygun günde)
            out.append(cands[-1])
    if out:
        return out
    dur = (end - start) if end is not None else None
    if dur is None or dur <= pd.Timedelta(0) or dur > pd.Timedelta(hours=MAX_H):
        return [(start, start + pd.Timedelta(hours=FALLBACK_H))]
    if dur > pd.Timedelta(hours=LONG_H):
        return [(end - pd.Timedelta(hours=LONG_H), end)]
    return [(start, end)]


def hours_of(a: pd.Timestamp, b: pd.Timestamp) -> pd.DatetimeIndex:
    """[a, b) aralığına değen saat kutuları (kutu h = h:00 .. h:59)."""
    if b <= a:
        return pd.DatetimeIndex([a.floor("h")])
    return pd.date_range(a.floor("h"), (b - pd.Timedelta(seconds=1)).floor("h"), freq="h")


def stadium_rings(max_ring: int = MAX_RING) -> dict[str, dict[str, int]]:
    return {s: ring_cells(encode(*xy, 6), max_ring) for s, xy in STADIUM_XY.items()}


def km(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def classify(u: pd.DataFrame, rings: dict | None = None) -> pd.DataFrame:
    """Her duyuruya kategori, yakın stadyumlar (halka 0-2) ve başlıktaki stadyum adı eklenir."""
    rings = rings or stadium_rings()
    u = u.copy()
    u["cat"] = [category(t, s) for t, s in zip(u.type, u.title)]
    u["geohash"] = [encode(a, b, 6) for a, b in zip(u.latitude, u.longitude)]
    for s, rc in rings.items():
        u[f"ring_{s}"] = u.geohash.map(rc).astype("Int64")
    u["near"] = [",".join(s for s in rings if not pd.isna(r[f"ring_{s}"])) for _, r in u.iterrows()]
    u["title_stadium"] = [",".join(title_stadiums(t)) for t in u.title]
    u["nearest_stadium"] = [min(STADIUM_XY, key=lambda s: km((a, b), STADIUM_XY[s])) for a, b in zip(u.latitude, u.longitude)]
    u["nearest_km"] = [round(min(km((a, b), xy) for xy in STADIUM_XY.values()), 2) for a, b in zip(u.latitude, u.longitude)]
    return u


def link_match_closures(u: pd.DataFrame, matches: pd.DataFrame) -> pd.DataFrame:
    """M kategorisindeki duyuruları maçlara bağlar. matches: match_id, stadium_id, kickoff_local."""
    u = u.copy()
    u["link_stadium"] = [ts.split(",")[0] if ts else ns for ts, ns in zip(u.title_stadium, u.nearest_stadium)]
    u["match_id"], u["lead_h"] = None, np.nan
    for i, r in u[u.cat == "M"].iterrows():
        mm = matches[matches.stadium_id == r.link_stadium]
        lead = (pd.Timestamp(r.start_local) - mm.kickoff_local).dt.total_seconds() / 3600
        ok = lead[(lead >= LINK_FROM_H) & (lead <= LINK_TO_H)]
        if len(ok):
            j = ok.abs().idxmin()
            u.at[i, "match_id"], u.at[i, "lead_h"] = str(mm.at[j, "match_id"]), float(ok[j])
    return u


def other_football_dates(u: pd.DataFrame, shared: dict | None = None) -> set:
    """Maçlarımıza bağlanmayan futbol kapamalarının (stadyum, gün) çiftleri. BJK-KAS ortak hücreleri yüzünden
    birinde olan, ötekine de işlenir (model_h1.stadium_event_dates ile aynı mantık)."""
    out = set()
    q = u[(u.cat == "M") & u.match_id.isna()]
    for s, t in zip(q.link_stadium, q.start_local):
        for sid in {s} | (shared or {}).get(s, set()):
            out.add((sid, pd.Timestamp(t).normalize()))
    return out


def closure_hours(u: pd.DataFrame, cats) -> pd.DataFrame:
    """Stadyum x saat tablosu: o saatte stadyumun halka 0-2'sinde verilen kategorilerden bir kapama var mı?"""
    rows = []
    stadiums = [c[5:] for c in u.columns if c.startswith("ring_")]
    for r in u[u.cat.isin(list(cats))].itertuples(index=False):
        near = [s for s in stadiums if not pd.isna(getattr(r, f"ring_{s}"))]
        if not near:
            continue
        for a, b in closure_intervals(r.start_local, r.end_local, r.title):
            for h in hours_of(a, b):
                for s in near:
                    rows.append((s, h, r.announcement_id, r.cat, getattr(r, f"ring_{s}")))
    return pd.DataFrame(rows, columns=["stadium_id", "datetime_local", "announcement_id", "cat", "ring"])


def window_hit(stadium_id: str, hours, hset: set) -> bool:
    return any((stadium_id, h) in hset for h in hours)


def load_closures(path: Path = UYM_CSV) -> pd.DataFrame:
    u = pd.read_csv(path, parse_dates=["start_local", "end_local"])
    if u.announcement_id.duplicated().any():
        sys.exit(f"{path.name}: tekrar eden announcement_id var")
    return u


# ---------------------------------------------------------------------------
# 2) Mekanizma (keşifsel)
# ---------------------------------------------------------------------------
ROADS = {
    "Dolmabahçe / Bomonti tüneli": r"dolmabahçe tünel|bomonti",
    "Stadyum çevresi": r"stad[a-zçğıöşü]* çevres|stat çevres",
    "TEM Seyrantepe": r"seyrantepe",
    "Kadıköy / Bağdat Caddesi": r"kadıköy|bağdat|kızıltoprak",
}


def coverage_table(m: pd.DataFrame, linked: set) -> pd.DataFrame:
    """Stadyum x sezon: iç saha maçı, kapama duyurusu bağlanan maç ve payı."""
    m = m.assign(closure=m.match_id.isin(linked).astype(int))
    t = (m.groupby(["stadium_id", "season", "fans_allowed"])
          .agg(n_matches=("match_id", "size"), n_with_closure=("closure", "sum")).reset_index())
    t["share"] = t.n_with_closure / t.n_matches
    return t


def mechanism(u: pd.DataFrame, m: pd.DataFrame):
    linked = u[(u.cat == "M") & u.match_id.notna()]
    first = linked.sort_values("start_local").drop_duplicates("match_id")
    lead = (first.groupby("link_stadium").lead_h.describe(percentiles=[0.25, 0.5, 0.75]).reset_index()
                 .rename(columns={"link_stadium": "stadium_id", "count": "n_matches", "25%": "q25", "50%": "median",
                                  "75%": "q75"}))
    roads = []
    for s, g in linked.groupby("link_stadium"):
        low = g.title.map(tr_lower)
        for name, pat in ROADS.items():
            k = int(low.str.contains(pat, regex=True).sum())
            if k:
                roads.append(dict(stadium_id=s, road=name, n_announcements=k, n_announcements_total=len(g),
                                  n_matches=g[low.str.contains(pat, regex=True)].match_id.nunique()))
    cov = coverage_table(m, set(linked.match_id))
    return cov, lead, pd.DataFrame(roads), first


def effect_comparison(x: pd.DataFrame, m: pd.DataFrame, linked: set) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Maç başına etki (M1 verisiyle, kontrol günlerine göre log hız farkı, %) ~ kapama duyurusu var mı +
    derbi + stadyum x sezon sabit etkisi. Sadece iki grubun da olduğu stadyum-sezonlar (aksi halde sabit etki
    farkı yutar). Seyircili maçlar. HC1 sağlam standart hata. p değerleri iki yönlü, 3 pencere için BH-FDR."""
    import statsmodels.formula.api as smf
    from statsmodels.stats.multitest import multipletests
    from model_concerts import per_event_effects
    e = per_event_effects(x)
    cols = ["match_id", "stadium_id", "season", "is_derby", "fans_allowed"]
    e = e.merge(m[cols], on="match_id")
    e["closure"] = e.match_id.isin(linked).astype(int)
    att = INTERIM / "attendance.csv"
    if att.exists():
        a = pd.read_csv(att, dtype={"match_id": str})
        a = a[a.attendance_source == "wikipedia"][["match_id", "attendance"]]
        e = e.merge(a, on="match_id", how="left")
    else:
        e["attendance"] = np.nan
    e = e[e.fans_allowed == 1].copy()
    e["cell"] = e.stadium_id + "_" + e.season
    both = e.groupby("cell").closure.agg(["min", "max"])
    e = e[e.cell.isin(both.index[(both["min"] == 0) & (both["max"] == 1)])]
    rows = []
    for spec, f, sub in [("A: stadyum x sezon + derbi", "effect_pct ~ closure + is_derby + C(cell)", e),
                         ("B: A + seyirci (10 bin)", "effect_pct ~ closure + is_derby + att10k + C(cell)",
                          e.dropna(subset=["attendance"]).assign(att10k=lambda d: d.attendance / 1e4))]:
        for w in ("pre", "during", "post"):
            d = sub[sub.window == w]
            if d.closure.nunique() < 2 or len(d) < 10:
                continue
            res = smf.ols(f, data=d).fit(cov_type="HC1")
            ci = res.conf_int().loc["closure"]
            rows.append(dict(spec=spec, window=w, n_matches=len(d), n_closure=int(d.closure.sum()),
                             mean_closure=d.loc[d.closure == 1, "effect_pct"].mean(),
                             mean_no_closure=d.loc[d.closure == 0, "effect_pct"].mean(),
                             diff_pp=res.params["closure"], ci_low=ci[0], ci_high=ci[1],
                             p_two_sided=res.pvalues["closure"], stadiums=",".join(sorted(d.stadium_id.unique()))))
    out = pd.DataFrame(rows)
    if len(out):
        out["q_bh"] = np.nan
        for spec, g in out.groupby("spec"):
            out.loc[g.index, "q_bh"] = multipletests(g.p_two_sided, method="fdr_bh")[1]
    return out, e


# ---------------------------------------------------------------------------
# 3) H1'in kapamalara karşı sağlamlığı
# ---------------------------------------------------------------------------
def control_starts(controls: pd.DataFrame, m: pd.DataFrame) -> pd.DataFrame:
    c = controls.merge(m[["match_id", "stadium_id", "kickoff_local"]], on="match_id", how="left")
    c["start"] = pd.to_datetime(c.control_date) + (c.kickoff_local - c.kickoff_local.dt.normalize())
    return c


def h1_robustness(inp, u, concert_set: set | None = None):
    from build_dataset import window_hours
    from model_h1 import (SHARED, drop_event_controls, main_sample, prepare, run_window_model, stadium_effects,
                          stadium_event_dates, summarize_scenario)
    m = inp["matches"]
    ids, _ = main_sample(inp)
    main_m = m[m.match_id.isin(ids)]
    ev = stadium_event_dates(inp["events"])
    fb = other_football_dates(u, SHARED)
    controls0, _ = drop_event_controls(inp["controls"], m, ev)
    controls_fb, _ = drop_event_controls(inp["controls"], m, ev | fb)

    nonmatch = u[~u.cat.isin(["M", "X"])]
    sets = {k: set(zip(h.stadium_id, h.datetime_local)) for k, h in
            {"EK": closure_hours(nonmatch, "EK"), "EKB": closure_hours(nonmatch, "EKB"),
             "EKBD": closure_hours(nonmatch, "EKBD")}.items()}
    hm = {k: main_m.apply(lambda r: window_hit(r.stadium_id, window_hours(r.kickoff_local), s), axis=1).to_numpy()
          for k, s in sets.items()}
    c = control_starts(controls_fb, m)
    hc = {k: np.array([window_hit(si, window_hours(st), s) for si, st in zip(c.stadium_id, c.start)], bool)
          for k, s in sets.items()}
    if concert_set is not None:
        hm["konser"] = main_m.apply(lambda r: window_hit(r.stadium_id, window_hours(r.kickoff_local), concert_set),
                                    axis=1).to_numpy()
        hc["konser"] = np.array([window_hit(si, window_hours(st), concert_set) for si, st in zip(c.stadium_id, c.start)],
                                bool)
    in_h1 = c.match_id.isin(ids).to_numpy()
    info = dict(n_matches=len(main_m), n_other_football_stadium_days=len(fb),
                n_controls_m1=int(controls0.match_id.isin(ids).sum()),
                n_controls_dropped_other_football=int(controls0.match_id.isin(ids).sum() - in_h1.sum()),
                **{f"n_matches_hit_{k}": int(v.sum()) for k, v in hm.items()},
                **{f"n_controls_hit_{k}": int(v[in_h1].sum()) for k, v in hc.items()})
    print(f"  Başka futbol günü yüzünden çıkan kontrol günü: {info['n_controls_dropped_other_football']}; "
          f"etkinlik/konser kapamasına değen maç {info['n_matches_hit_EK']}, kontrol günü {info['n_controls_hit_EK']}; "
          f"her türlü kapamaya değen kontrol günü {info['n_controls_hit_EKBD']}")

    # Çıkarılanların listesi (rapor ve kontrol için)
    by_hour = {k: h for k, h in {"EKB": closure_hours(nonmatch, "EKB"), "EKBD": closure_hours(nonmatch, "EKBD")}.items()}
    aud = []
    for r, hit in zip(main_m.itertuples(index=False), hm["EKB"]):
        if hit:
            hh = set(window_hours(r.kickoff_local))
            q = by_hour["EKB"][(by_hour["EKB"].stadium_id == r.stadium_id) & by_hour["EKB"].datetime_local.isin(hh)]
            aud.append(dict(kind="maç", match_id=r.match_id, stadium_id=r.stadium_id, day=r.kickoff_local,
                            announcement_ids=",".join(map(str, sorted(set(q.announcement_id)))),
                            cats="".join(sorted(set(q.cat)))))
    for r, hit, ok in zip(c.itertuples(index=False), hc["EKBD"], in_h1):
        if hit and ok:
            hh = set(window_hours(r.start))
            q = by_hour["EKBD"][(by_hour["EKBD"].stadium_id == r.stadium_id) & by_hour["EKBD"].datetime_local.isin(hh)]
            aud.append(dict(kind="kontrol günü", match_id=r.match_id, stadium_id=r.stadium_id, day=r.start,
                            announcement_ids=",".join(map(str, sorted(set(q.announcement_id)))),
                            cats="".join(sorted(set(q.cat)))))
    audit = pd.DataFrame(aud)

    rows, st_rows = [], []

    def run(name, mm, cc):
        x = prepare(mm, cc, inp)
        res, terms = run_window_model(x)
        t = summarize_scenario(name, x, res, terms)
        t["n_control_days"] = int(cc.match_id.isin(set(mm.match_id)).sum())
        rows.append(t)
        st_rows.append(stadium_effects(x.copy()).assign(scenario=name))
        return x

    keep_c = lambda mask: controls_fb[~mask].reset_index(drop=True)  # noqa: E731
    x_main = run("M1_main", main_m, controls0)
    run("R_kapama_futbol", main_m, controls_fb)
    run("R_kapama_etkinlik", main_m[~hm["EK"]], keep_c(hc["EK"]))
    run("R_kapama_tum", main_m[~hm["EKB"]], keep_c(hc["EKBD"]))
    if concert_set is not None:
        run("R_kapama_konser", main_m[~(hm["EKB"] | hm["konser"])], keep_c(hc["EKBD"] | hc["konser"]))

    rob = pd.concat(rows, ignore_index=True)
    f = PROCESSED / "model_h1_results.csv"
    if f.exists():
        ref = pd.read_csv(f)
        ref = ref[ref.scenario == "M1_main"].set_index("window").effect_pct
        diff = (rob[rob.scenario == "M1_main"].set_index("window").effect_pct - ref).abs().max()
        info["m1_main_max_abs_diff_vs_model_h1"] = float(diff)
        print(f"  M1_main, model_h1_results.csv ile en büyük fark: {diff:.2e} puan "
              f"({'AYNI' if diff < 1e-6 else 'FARKLI: model_h1.py yeniden çalıştırılmalı'})")
    return rob, pd.concat(st_rows, ignore_index=True), audit, info, x_main


def other_football_table(u: pd.DataFrame, events) -> pd.DataFrame:
    from model_h1 import stadium_event_dates
    ev = stadium_event_dates(events)
    q = u[(u.cat == "M") & u.match_id.isna()].copy()
    q["day"] = q.start_local.dt.normalize()
    t = (q.groupby(["link_stadium", "day"])
          .agg(n_announcements=("announcement_id", "size"), first_title=("title", "first")).reset_index()
          .rename(columns={"link_stadium": "stadium_id"}))
    t["in_events_csv"] = [(s, d) in ev for s, d in zip(t.stadium_id, t.day)]
    return t


# ---------------------------------------------------------------------------
# 4) Şekil ve rapor
# ---------------------------------------------------------------------------
def tr(v, nd=1):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    return f"{v:.{nd}f}".replace(".", ",")


def pf(p):
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "–"
    return "<0,0001" if p < 1e-4 else tr(p, 4)


def make_figure(cov: pd.DataFrame, first: pd.DataFrame) -> str | None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker  # noqa: F401
    from report_model_h1 import BLUE, INK, INK2, ORANGE
    FIGURES.mkdir(parents=True, exist_ok=True)
    c = cov[(cov.fans_allowed == 1) & cov.stadium_id.isin(["BJK", "FB", "GS"])]
    if c.empty or first.empty:
        return None
    seasons = sorted(c.season.unique())
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.8), gridspec_kw=dict(width_ratios=[1.3, 1]))
    colors = {"BJK": INK, "FB": BLUE, "GS": ORANGE}
    wdt = 0.26
    for k, s in enumerate(["BJK", "FB", "GS"]):
        q = c[c.stadium_id == s].set_index("season").reindex(seasons)
        a1.bar(np.arange(len(seasons)) + (k - 1) * wdt, 100 * q.share.fillna(0), wdt, color=colors[s], label=s)
    a1.set_xticks(range(len(seasons)))
    a1.set_xticklabels(seasons, fontsize=7.5)
    a1.set_ylabel("Kapama duyurusu olan maç (%)", fontsize=8)
    a1.set_title("Seyircili iç saha maçları", fontsize=8.5, color=INK)
    a1.legend(fontsize=7, frameon=False)
    bins = np.arange(-8, 3.5, 0.5)
    for s in ["BJK", "FB", "GS"]:
        v = first[first.link_stadium == s].lead_h
        if len(v):
            a2.hist(v, bins=bins, histtype="step", lw=1.5, color=colors[s], label=f"{s} (n={len(v)})")
    a2.axvline(0, color=INK2, lw=0.8, ls="--")
    a2.set_xlabel("İlk kapama duyurusu, başlamaya göre saat", fontsize=8)
    a2.set_ylabel("Maç sayısı", fontsize=8)
    a2.set_title("İlk kapama duyurusu ne zaman?", fontsize=8.5, color=INK)
    a2.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    a2.legend(fontsize=7, frameon=False, loc="upper left")
    for ax in (a1, a2):
        ax.tick_params(labelsize=7.5)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
    fig.tight_layout()
    f = FIGURES / "kapama_mekanizma.png"
    fig.savefig(f, dpi=200)
    fig.savefig(f.with_suffix(".pdf"))
    plt.close(fig)
    return f.name


SCEN_LABEL = {"M1_main": "M1 (ana sonuç)",
              "R_kapama_futbol": "Başka futbol günleri de etkinlik günü",
              "R_kapama_etkinlik": "+ etkinlik/konser kapamalı günler çıkarıldı",
              "R_kapama_tum": "+ bütün maç dışı kapamalar çıkarıldı",
              "R_kapama_konser": "+ konser akşamları da çıkarıldı"}


def write_report(u, cov, lead, roads, ofb, comp, rob, rob_st, audit, info, fig):
    n_cat = u.cat.value_counts()
    near = u[u.near != ""]
    L = ["# Yol kapama duyuruları (İBB UYM) ve maç etkisi", "",
         "*`src/model_closures.py` tarafından üretildi. Sayıların hepsi `data/processed/kapama_*.csv` dosyalarında.*", "",
         "## Veri", "",
         f"- Kaynak: İBB Açık Veri Portalı, \"Ulaşım Yönetim Merkezi Trafik Duyuruları Verisi\" (27.11.2026'da okundu), "
         f"`data/external/{UYM_CSV.name}`: 5 duyuru türü, 01.07.2020-31.01.2025, stadyumlara en çok 4 km: "
         f"**{len(u)} duyuru**, {len(near)} tanesi bir stadyumun halka 0-2'sinde.",
         "- Kategori başlıktaki kelimelerden çıkarıldı (kurallar `model_closures.py` başında):", "",
         "| Kategori | Duyuru | Halka 0-2'de |", "|---|---|---|"]
    for k, lab in CATEGORY_LABEL.items():
        L.append(f"| {lab} | {int(n_cat.get(k, 0))} | {int((near.cat == k).sum())} |")
    L += ["", "- UYM her kapamayı kaydetmiyor ve kayıt alışkanlığı yıllara göre değişiyor (aşağıdaki kapsam tablosu). "
          "Bu yüzden \"duyuru yok\" kapama olmadığı anlamına gelmez.", ""]

    L += ["## 1. Mekanizma: maç günü yol kapamaları (keşifsel)", ""]
    lk = u[(u.cat == "M") & u.match_id.notna()]
    L += [f"{int((u.cat == 'M').sum())} maç/futbol duyurusundan {len(lk)} tanesi {lk.match_id.nunique()} iç saha "
          "maçımıza bağlandı. Başakşehir ve Kasımpaşa maçları için hiç kapama duyurusu yok.", "",
          "Kapama duyurusu olan maç payı (seyircili maçlar):", "",
          "| Stadyum | " + " | ".join(sorted(cov[cov.fans_allowed == 1].season.unique())) + " |",
          "|---" * (cov[cov.fans_allowed == 1].season.nunique() + 1) + "|"]
    cf = cov[cov.fans_allowed == 1]
    for s in ["BJK", "FB", "GS", "IBFK", "KAS"]:
        cells = []
        for se in sorted(cf.season.unique()):
            q = cf[(cf.stadium_id == s) & (cf.season == se)]
            cells.append(f"{int(q.n_with_closure.iloc[0])}/{int(q.n_matches.iloc[0])}" if len(q) else "–")
        L.append(f"| {s} | " + " | ".join(cells) + " |")
    L += ["", "İlk kapama duyurusunun maç başlamasına göre zamanı (saat, eksi = önce):", "",
          "| Stadyum | Maç | Medyan | Çeyrekler arası |", "|---|---|---|---|"]
    for r in lead.itertuples(index=False):
        L.append(f"| {r.stadium_id} | {int(r.n_matches)} | {tr(r.median)} | {tr(r.q25)} .. {tr(r.q75)} |")
    if len(roads):
        L += ["", "Duyurularda geçen yollar:", "", "| Stadyum | Yol | Duyuru | Maç |", "|---|---|---|---|"]
        for r in roads.itertuples(index=False):
            L.append(f"| {r.stadium_id} | {r.road} | {r.n_announcements}/{r.n_announcements_total} | {r.n_matches} |")
    if fig:
        L += ["", f"![Kapama mekanizması](figures/{fig})"]
    L += ["", "Okuma: ilk kapama duyurusu çoğunlukla maçtan 2-4 saat önce geliyor. Bu, M1'in \"maç öncesi\" penceresi "
          "(-3..-1) ve olay çalışmasındaki erken yavaşlama (-4'ten itibaren) ile aynı zaman. Yani yol kapamaları "
          "erken yavaşlamanın olası açıklamalarından biri; ama tek başına kanıt değil, çünkü kapama ve erken gelen "
          "seyirci aynı saatlere düşüyor.", ""]
    if len(comp):
        L += ["Kapama duyurusu olan ve olmayan maçların etkisi (aynı stadyum-sezon içinde, seyircili maçlar, maç başına "
              "fark %; HC1 standart hata, iki yönlü p, BH-FDR):", "",
              "| Model | Pencere | Maç (kapamalı) | Ortalama: kapamalı / kapamasız | Fark, puan [%95 GA] | p | q |",
              "|---|---|---|---|---|---|---|"]
        for r in comp.itertuples(index=False):
            L.append(f"| {r.spec} | {WINDOW_LABEL[r.window]} | {r.n_matches} ({r.n_closure}) | {tr(r.mean_closure)} / "
                     f"{tr(r.mean_no_closure)} | {tr(r.diff_pp)} [{tr(r.ci_low)}; {tr(r.ci_high)}] | "
                     f"{pf(r.p_two_sided)} | {pf(r.q_bh)} |")
        sig = comp[comp.q_bh < 0.05]
        if sig.empty:
            L += ["", "Aynı stadyum ve sezonda, kapama duyurusu olan maçların etkisi olmayanlardan anlamlı biçimde "
                  "farklı değil (hiçbir pencerede q < 0,05 yok). İki olası açıklama: (a) UYM kapamaların hepsini "
                  "kaydetmiyor, yani \"duyuru yok\" maçların bir kısmında da yol kapanmış olabilir; (b) kapamanın "
                  "ek etkisi seyirci trafiğinin etkisinin yanında küçük."]
        else:
            L += ["", "q < 0,05 olan pencereler: " + ", ".join(f"{r.spec} / {WINDOW_LABEL[r.window]} ({tr(r.diff_pp)} puan)"
                                                          for r in sig.itertuples(index=False)) + "."]
        L += ["", "Dikkat: kapama kararı maçın büyüklüğüne ve riskine göre veriliyor (derbi, kalabalık, Avrupa "
              "maçı), ayrıca UYM'nin kayıt tutma alışkanlığı değişiyor. Fark nedensel okunmamalı.", ""]

    L += ["## 2. events.csv'de olmayan futbol günleri", "",
          f"Maçlarımıza bağlanmayan futbol duyuruları {len(ofb)} (stadyum, gün) çifti veriyor; "
          f"**{int((~ofb.in_events_csv).sum())}** tanesi events.csv'de yok (Avrupa kupası, başka takımların bu stadyumdaki "
          "maçları, açık antrenman). Bu günler sağlamlık senaryolarında kontrol günü olarak kullanılmadı.", "",
          "| Stadyum | Gün | Duyuru | events.csv'de | İlk başlık |", "|---|---|---|---|---|"]
    for r in ofb[~ofb.in_events_csv].itertuples(index=False):
        L.append(f"| {r.stadium_id} | {r.day:%d.%m.%Y} | {r.n_announcements} | hayır | {r.first_title[:90]} |")

    L += ["", "## 3. H1 sonucu yol kapamalarına karşı sağlam mı?", "",
          f"- Başka futbol günü yüzünden çıkan kontrol günü: **{info['n_controls_dropped_other_football']}** "
          f"(M1'deki {info['n_controls_m1']} kontrol gününden).",
          f"- Penceresi (-3..+3) maç dışı bir etkinlik/konser kapamasına değen maç: **{info['n_matches_hit_EK']}**, "
          f"kontrol günü: **{info['n_controls_hit_EK']}**.",
          f"- Sebebi açık maç dışı bir kapamaya (etkinlik, konser, bakım) değen maç: **{info['n_matches_hit_EKB']}**; "
          f"herhangi bir maç dışı kapamaya değen kontrol günü: **{info['n_controls_hit_EKBD']}**.", ""]
    L += ["Tablodaki maç sayısı, kendisi çıkarılan maçlardan biraz daha fazla düşebilir: kontrol günleri çıkarılınca "
          "bazı maçların en az 3 kontrol günü kuralını sağlayan hücre-saati kalmıyor. Çıkarılan maç ve kontrol "
          "günlerinin listesi `data/processed/kapama_cikarilanlar.csv`.", ""]
    if "m1_main_max_abs_diff_vs_model_h1" in info:
        L += [f"Kontrol: buradaki M1_main, `model_h1.py` sonucuyla en fazla {info['m1_main_max_abs_diff_vs_model_h1']:.1e} "
              "puan farklı (aynı model).", ""]
    L += ["| Senaryo | Pencere | Maç | Kontrol günü | Etki % [%95 GA] | Holm p (tek yönlü) |", "|---|---|---|---|---|---|"]
    for r in rob.itertuples(index=False):
        L.append(f"| {SCEN_LABEL.get(r.scenario, r.scenario)} | {r.window} | {r.n_matches} | {r.n_control_days} | "
                 f"{tr(r.effect_pct, 2)} [{tr(r.effect_pct_low, 2)}; {tr(r.effect_pct_high, 2)}] | {pf(r.p_holm)} |")
    L += ["", "Stadyum bazında (maç sonrası penceresi, %):", "",
          "| Stadyum | " + " | ".join(SCEN_LABEL.get(s, s) for s in rob_st.scenario.unique()) + " |",
          "|---" * (rob_st.scenario.nunique() + 1) + "|"]
    for s in rob_st.stadium_id.unique():
        cells = []
        for sc in rob_st.scenario.unique():
            q = rob_st[(rob_st.stadium_id == s) & (rob_st.scenario == sc) & (rob_st.window == "post")]
            cells.append(f"{tr(q.effect_pct.iloc[0], 2)} (n={int(q.n_matches.iloc[0])})" if len(q) else "–")
        L.append(f"| {s} | " + " | ".join(cells) + " |")

    L += ["", "## Sınırlılıklar", "",
          "- UYM her kapamayı kaydetmiyor; kayıt alışkanlığı yıllara ve stadyumlara göre değişiyor (Beşiktaş maçları "
          "2021-23'te neredeyse hep kayıtlı, Başakşehir ve Kasımpaşa hiç).",
          "- Duyurunun başlangıç saati, kapamanın değil duyurunun saati. Önceden yapılan duyurular için kapamanın son "
          "12 saatte olduğu varsayıldı; başlıkta saat aralığı varsa o kullanıldı.",
          "- Kategori başlıktaki kelimelerden çıkarıldı; sebep yazmayan duyurular (D) maç günlerinde maçın kendisi "
          "için olabileceğinden maçları çıkarmak için kullanılmadı.",
          "- Duyurunun koordinatı kapanan yolun bir noktası; uzun bir tünelin (ör. Dolmabahçe-Bomonti) etkisi bu "
          "noktanın hücresinden daha geniş bir alana yayılabilir.", ""]
    (REPORTS / "KAPAMA_RAPORU.md").write_text("\n".join(L), encoding="utf-8")


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-concerts", action="store_true", help="konserli senaryoyu atla")
    args = ap.parse_args()
    from model_h1 import SHARED, load_inputs

    inp = load_inputs()
    m = inp["matches"]
    u = classify(load_closures())
    u = link_match_closures(u, m)
    print(f"UYM: {len(u)} duyuru; kategoriler {u.cat.value_counts().to_dict()}; "
          f"halka 0-2'de {int((u.near != '').sum())}")
    lk = u[(u.cat == "M") & u.match_id.notna()]
    print(f"Maç kapaması: {int((u.cat == 'M').sum())} duyuru, {len(lk)} tanesi {lk.match_id.nunique()} maça bağlandı")

    print("\n1) Mekanizma")
    cov, lead, roads, first = mechanism(u, m)
    print(cov[cov.fans_allowed == 1].pivot(index="stadium_id", columns="season", values="n_with_closure")
          .fillna(0).astype(int).to_string())
    ofb = other_football_table(u, inp["events"])
    print(f"  maçlarımıza bağlanmayan futbol günü: {len(ofb)}, events.csv'de olmayan: {int((~ofb.in_events_csv).sum())}")

    concert_set = None
    if not args.no_concerts:
        from model_concerts import concert_hours, load_concerts, venue_links
        ch = concert_hours(load_concerts(), venue_links(), SHARED)
        concert_set = set(zip(ch.stadium_id, ch.datetime_local))

    print("\n2) H1 sağlamlığı")
    rob, rob_st, audit, info, x_main = h1_robustness(inp, u, concert_set)
    print(rob[["scenario", "window", "n_matches", "n_control_days", "effect_pct", "effect_pct_low",
               "effect_pct_high"]].round(3).to_string(index=False))

    print("\n3) Kapamalı ve kapamasız maçların etkisi")
    comp, per_match = effect_comparison(x_main, m, set(lk.match_id))
    if len(comp):
        print(comp[["spec", "window", "n_matches", "n_closure", "diff_pp", "ci_low", "ci_high", "p_two_sided",
                    "q_bh"]].round(3).to_string(index=False))

    PROCESSED.mkdir(parents=True, exist_ok=True)
    cols = ["announcement_id", "type", "cat", "start_local", "end_local", "latitude", "longitude", "geohash", "near",
            "title_stadium", "link_stadium", "match_id", "lead_h", "title"]
    u[cols].to_csv(PROCESSED / "kapama_duyurular.csv", index=False)
    cov.to_csv(PROCESSED / "kapama_mac_kapsam.csv", index=False)
    lead.to_csv(PROCESSED / "kapama_zamanlama.csv", index=False)
    roads.to_csv(PROCESSED / "kapama_yollar.csv", index=False)
    ofb.to_csv(PROCESSED / "kapama_diger_futbol.csv", index=False)
    rob.to_csv(PROCESSED / "kapama_h1_saglamlik.csv", index=False)
    rob_st.to_csv(PROCESSED / "kapama_h1_stadyum.csv", index=False)
    audit.to_csv(PROCESSED / "kapama_cikarilanlar.csv", index=False)
    comp.to_csv(PROCESSED / "kapama_etki_karsilastirma.csv", index=False)
    per_match.to_csv(PROCESSED / "kapama_mac_etkileri.csv", index=False)
    (PROCESSED / "kapama_manifest.json").write_text(json.dumps(
        dict(info, n_announcements=len(u), categories=u.cat.value_counts().to_dict(), max_ring=MAX_RING,
             link_hours=[LINK_FROM_H, LINK_TO_H], long_h=LONG_H, max_h=MAX_H, fallback_h=FALLBACK_H,
             with_concerts=concert_set is not None), indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    fig = make_figure(cov, first)
    write_report(u, cov, lead, roads, ofb, comp, rob, rob_st, audit, info, fig)
    print("\nBitti. Rapor: reports/KAPAMA_RAPORU.md")


if __name__ == "__main__":
    main()
