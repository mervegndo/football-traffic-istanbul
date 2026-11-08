#!/usr/bin/env python3
"""
build_dataset.py - İBB hücre verisini analize hazır hâle getirir ve diğer kaynaklarla birleştirir.

Sorumlu: Merve. Kurallar: PROJE_REHBERI.md bölüm 4 (halka, ortak hücreler, sabit hücre paneli, kapsam).

Komutlar (proje kök klasöründen, .venv aktifken):
  python src/build_dataset.py panel [--min-share 0.80]
      1) Sabit hücre panelini seçer       -> data/interim/cell_panel.csv
      2) Stadyum x saat tablosunu kurar   -> data/interim/stadium_hourly.parquet
      Sadece traffic_cells.parquet gerekir (collect_ibb.py combine çıktısı).

  python src/build_dataset.py wincov --stadium FB --kickoff "2023-10-22 19:00"
      Tek bir stadyum/gün/başlama saati için pencere kapsamını gösterir (kontrol amaçlı).

Emre'nin control_days.py'si kapsamı şöyle kullanır:
  from build_dataset import load_stadium_hourly, window_coverage
  sh = load_stadium_hourly()
  window_coverage(sh, "FB", pd.Timestamp("2023-10-29 19:00"))   # -> 0.0 ile 1.0 arası

  python src/build_dataset.py merge
      Panel hücreleri x saat tablosuna maç, hava ve takvim bilgisini ekler
      -> data/processed/analysis_dataset.parquet   (regresyon ve Faz 2 modelleri için)
      Gerekli: matches.csv, weather_hourly.csv. calendar.csv yoksa uyarır, takvim sütunları boş kalır.

  python src/build_dataset.py events
      Her maç ve kontrol günü için rel_hour -6...+6 saatlik stadyum düzeyi tablo
      -> data/processed/match_windows.parquet      (H1 testleri, placebo, saatlik eğriler için)
      Gerekli: matches.csv. control_days.csv yoksa sadece maç günleri yazılır.
      control_days.csv varsa ayrıca hücre düzeyinde baseline (kontrol günlerinin medyanı, hücre x rel_hour) ve fark:
      -> data/processed/match_windows_cells.parquet  gün x hücre x rel_hour
      -> data/processed/match_effects.csv            maç x pencere x halka grubu   (H1, H2-H6 testlerinin girdisi)
      -> data/processed/match_effects_hourly.csv     maç x rel_hour x halka grubu  (saatlik eğriler)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"

MIN_SHARE = 0.80   # sabit hücre paneli eşiği (rehber bölüm 4). Karar değişirse sadece bu sayı değişir.
WINDOW = range(-3, 4)  # rel_hour -3 ... +3 (pre + during + post), kapsam bu 7 saatte ölçülür
MIN_WINDOW_COVERAGE = 0.80
CURVE = range(-6, 7)   # saatlik eğriler için rel_hour -6 ... +6
STADIUM_IDS = ["FB", "BJK", "GS", "IBFK", "KAS"]
ANALYSIS_START = pd.Timestamp("2020-08-01")  # analiz dönemi: 2020-21 sezonu öncesi -> Ocak 2025 (hava/takvim de buradan başlıyor)


# ---------------------------------------------------------------------------
# 1) Sabit hücre paneli
# ---------------------------------------------------------------------------
def build_cell_panel(tc: pd.DataFrame, min_share: float) -> pd.DataFrame:
    """Her stadyum-hücre için tüm dönemde kaç saat veri olduğunu hesaplar, eşiği geçenleri panele alır.

    Neden? Bazı hücreler gelip gidiyor (ör. Haziran 2021'deki geçici hücreler, Başakşehir'de %71 görünen
    94 km/s'lik otoyol hücresi). Halka ortalamasını hep AYNI hücrelerle hesaplamazsak, trafik değişmese
    bile "hangi hücre o gün veri verdi" yüzünden ortalama değişir ve sahte bir maç etkisi görürüz.
    """
    all_hours = pd.date_range(tc.datetime_local.min().normalize(),
                              tc.datetime_local.max().normalize() + pd.Timedelta(hours=23), freq="h")
    g = (tc.groupby(["stadium_id", "geohash", "ring"])
           .agg(hours_present=("datetime_local", "nunique"),
                median_speed=("avg_speed", "median"),
                median_vehicles=("n_vehicles", "median"))
           .reset_index())
    g["share_hours"] = (g.hours_present / len(all_hours)).round(4)
    g["in_panel"] = g.share_hours >= min_share
    # Aynı hücre başka bir stadyumun halkasında da varsa yaz (BJK-KAS ortak hücreleri)
    owners = g[g.in_panel].groupby("geohash").stadium_id.apply(lambda s: set(s))
    g["shared_with"] = [",".join(sorted(owners.get(gh, set()) - {sid})) if ok else ""
                        for gh, sid, ok in zip(g.geohash, g.stadium_id, g.in_panel)]
    return g.sort_values(["stadium_id", "ring", "geohash"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 2) Stadyum x saat tablosu
# ---------------------------------------------------------------------------
def build_stadium_hourly(tc: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    """Her stadyum ve HER saat için (verisi olmayan saatler dahil) bir satır.

    Sütunlar:
      n_panel_cells     o stadyumun panelindeki hücre sayısı (sabit)
      n_cells_present   o saatte verisi olan panel hücresi sayısı
      coverage          n_cells_present / n_panel_cells
      speed_r0, speed_r1, speed_r2   halka bazında ortalama hız (hücrelerin basit ortalaması)
      speed_r01         halka 0 ve 1 birlikte (H1'in ana ölçüsü)
      vehicles_r01      halka 0-1 toplam araç sayısı (sadece göreli yoğunluk göstergesi)
    Hücrelerin BASİT ortalaması alınıyor: her hücre eşit ağırlıkta. Araç sayısıyla ağırlıklı ortalama
    ileride sağlamlık kontrolü olarak denenebilir.
    """
    keep = panel[panel.in_panel][["stadium_id", "geohash", "ring"]]
    d = tc.merge(keep, on=["stadium_id", "geohash", "ring"], how="inner")
    d["r01"] = d.ring <= 1

    by_ring = d.pivot_table(index=["stadium_id", "datetime_local"], columns="ring",
                            values="avg_speed", aggfunc="mean")
    by_ring.columns = [f"speed_r{int(c)}" for c in by_ring.columns]
    r01 = (d[d.r01].groupby(["stadium_id", "datetime_local"])
             .agg(speed_r01=("avg_speed", "mean"), vehicles_r01=("n_vehicles", "sum")))
    cnt = d.groupby(["stadium_id", "datetime_local"]).geohash.nunique().rename("n_cells_present")
    agg = pd.concat([cnt, by_ring, r01], axis=1)

    hours = pd.date_range(tc.datetime_local.min().normalize(),
                          tc.datetime_local.max().normalize() + pd.Timedelta(hours=23), freq="h")
    full = pd.MultiIndex.from_product([sorted(keep.stadium_id.unique()), hours],
                                      names=["stadium_id", "datetime_local"])
    out = agg.reindex(full).reset_index()
    out["n_cells_present"] = out.n_cells_present.fillna(0).astype(int)
    npc = keep.groupby("stadium_id").size().rename("n_panel_cells")
    out = out.merge(npc, on="stadium_id")
    out["coverage"] = (out.n_cells_present / out.n_panel_cells).round(4)
    for c in ["speed_r0", "speed_r1", "speed_r2"]:
        if c not in out:
            out[c] = float("nan")  # örn. BJK'nın halka 0'ı yok
    cols = ["datetime_local", "stadium_id", "n_panel_cells", "n_cells_present", "coverage",
            "speed_r0", "speed_r1", "speed_r2", "speed_r01", "vehicles_r01"]
    return out[cols].sort_values(["stadium_id", "datetime_local"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Kapsam yardımcıları (control_days.py de kullanır)
# ---------------------------------------------------------------------------
def load_stadium_hourly() -> pd.DataFrame:
    f = INTERIM / "stadium_hourly.parquet"
    if not f.exists():
        sys.exit(f"{f} yok. Önce: python src/build_dataset.py panel")
    return pd.read_parquet(f)


def window_hours(kickoff: pd.Timestamp) -> pd.DatetimeIndex:
    """rel_hour -3...+3 saatleri. rel_hour = floor(saat) - floor(kickoff), yani 20:45 maçında 0 = 20:00 kutusu.
    Gece yarısını geçen pencereler doğru çalışır (21:45 maçında +3 = ertesi gün 00:00)."""
    base = kickoff.floor("h")
    return pd.DatetimeIndex([base + pd.Timedelta(hours=k) for k in WINDOW])


def window_coverage(sh: pd.DataFrame, stadium_id: str, kickoff: pd.Timestamp) -> float:
    """Pencere kapsamı = verisi olan (panel hücresi x saat) / (panel hücre sayısı x 7).
    Kontrol günü için 'kickoff' = kontrol tarihinde maçın başlama saati (aynı saatler karşılaştırılır)."""
    s = sh[sh.stadium_id == stadium_id].set_index("datetime_local")
    hrs = window_hours(kickoff)
    present = s.n_cells_present.reindex(hrs).fillna(0).sum()
    return float(present / (s.n_panel_cells.iloc[0] * len(hrs)))



# ---------------------------------------------------------------------------
# 3) Diğer kaynakları okuma (şemalar: PROJE_REHBERI bölüm 5)
# ---------------------------------------------------------------------------
def window_label(rel: int) -> str:
    """H1 pencereleri: pre = -3..-1, during = 0..+1, post = +2..+3. Diğerleri 'outside' (sadece eğriler için)."""
    if -3 <= rel <= -1:
        return "pre"
    if 0 <= rel <= 1:
        return "during"
    if 2 <= rel <= 3:
        return "post"
    return "outside"


def need(name: str) -> Path:
    f = INTERIM / name
    if not f.exists():
        sys.exit(f"{f} yok. Drive'daki 'interim' klasöründen indirip data/interim/ içine koyun.")
    return f


def load_matches() -> pd.DataFrame:
    """matches.csv'yi okur. Sadece bizim 5 stadyumdaki maçları döndürür (stadium_id dolu olanlar)."""
    m = pd.read_csv(need("matches.csv"), dtype={"match_id": str, "stadium_id": str})
    m["kickoff_local"] = pd.to_datetime(m.kickoff_local)
    m["date"] = m.kickoff_local.dt.normalize()
    m = m[m.stadium_id.isin(STADIUM_IDS)].copy()
    dup = m.match_id.duplicated().sum()
    if dup:
        sys.exit(f"matches.csv'de {dup} tekrar eden match_id var, önce düzeltilmeli.")
    # overlap_same_day: Emre eklediyse kontrol et, eklemediyse hesapla (BJK ve KAS aynı gün iç sahada)
    hosts = m.groupby("date").stadium_id.apply(set)
    both = set(hosts[hosts.apply(lambda x: {"BJK", "KAS"} <= x)].index)
    calc = (m.date.isin(both) & m.stadium_id.isin(["BJK", "KAS"])).astype(int)
    if "overlap_same_day" in m:
        diff = int((m.overlap_same_day.fillna(0).astype(int) != calc).sum())
        if diff:
            print(f"  ! UYARI: overlap_same_day {diff} maçta hesaplananla uyuşmuyor, kontrol edin.")
    else:
        m["overlap_same_day"] = calc
    print(f"  maç: {len(m)} (5 stadyumda iç saha), overlap_same_day=1: {int(m.overlap_same_day.sum())} maç, "
          f"{len(both)} tarih")
    return m


def load_weather() -> pd.DataFrame:
    w = pd.read_csv(need("weather_hourly.csv"), dtype={"stadium_id": str})
    w["datetime_local"] = pd.to_datetime(w.datetime_local)
    dup = w.duplicated(["stadium_id", "datetime_local"]).sum()
    if dup:
        sys.exit(f"weather_hourly.csv'de {dup} tekrar eden (stadium_id, datetime_local) var.")
    return w


def load_calendar() -> pd.DataFrame | None:
    f = INTERIM / "calendar.csv"
    if not f.exists():
        print("  ! calendar.csv yok: tatil/arife/kısıtlama sütunları boş kalacak.")
        return None
    c = pd.read_csv(f)
    c["date"] = pd.to_datetime(c.date)
    return c


# ---------------------------------------------------------------------------
# 4) merge: hücre x saat analiz tablosu
# ---------------------------------------------------------------------------
def build_analysis_dataset(tc, panel, m, w, cal) -> pd.DataFrame:
    keep = panel[panel.in_panel][["stadium_id", "geohash", "ring"]]
    d = tc.merge(keep, on=["stadium_id", "geohash", "ring"], how="inner")
    d = d[d.datetime_local >= ANALYSIS_START]
    d["date"] = d.datetime_local.dt.normalize()
    d["hour"] = d.datetime_local.dt.hour
    d["dow"] = d.datetime_local.dt.day_of_week          # 0 = Pazartesi
    d["is_weekend"] = (d.dow >= 5).astype(int)
    d["year_month"] = d.datetime_local.dt.strftime("%Y-%m")
    # O gün 5 stadyumdan herhangi birinde maç var mı (kontrol günü kuralı için de gerekli)
    d["any_match_day"] = d.date.isin(set(m.date)).astype(int)

    # Her maçın kendi stadyumunda rel_hour -6..+6 saatlerini işaretle
    base = m.kickoff_local.dt.floor("h")
    ann = pd.concat([pd.DataFrame({"stadium_id": m.stadium_id.values, "match_id": m.match_id.values,
                                   "datetime_local": (base + pd.Timedelta(hours=k)).values, "rel_hour": k})
                     for k in CURVE], ignore_index=True)
    if ann.duplicated(["stadium_id", "datetime_local"]).any():
        sys.exit("Aynı stadyumda iki maçın -6..+6 saatleri çakışıyor, matches.csv'yi kontrol edin.")
    ann["window"] = ann.rel_hour.map(window_label)
    ann["rel_hour"] = ann.rel_hour.astype("Int64")
    d = d.merge(ann, on=["stadium_id", "datetime_local"], how="left")
    attrs = ["match_id", "season", "home_team", "away_team", "is_derby", "fans_allowed", "overlap_same_day"]
    d = d.merge(m[[c for c in attrs if c in m]], on="match_id", how="left")

    wcols = [c for c in w.columns if c not in ("stadium_id", "datetime_local")]
    d = d.merge(w, on=["stadium_id", "datetime_local"], how="left")
    if cal is not None:
        d = d.merge(cal, on="date", how="left")
    order = ["datetime_local", "date", "hour", "dow", "is_weekend", "year_month", "stadium_id", "geohash", "ring",
             "min_speed", "max_speed", "avg_speed", "n_vehicles", "any_match_day", "match_id", "rel_hour", "window"]
    rest = [c for c in d.columns if c not in order]
    d = d[order + rest].sort_values(["stadium_id", "geohash", "datetime_local"]).reset_index(drop=True)
    miss_w = d[wcols].isna().all(axis=1).mean() if wcols else 1.0
    print(f"  hava verisi olmayan satır oranı: {miss_w:.2%}")
    return d


# ---------------------------------------------------------------------------
# 5) events: maç ve kontrol günleri, stadyum düzeyinde, rel_hour -6..+6
# ---------------------------------------------------------------------------
def event_hours(m, cd) -> pd.DataFrame:
    """Her maç günü ve her kontrol günü için rel_hour -6..+6 saatleri (tek satır = gün x göreli saat).
    Kontrol gününde maçın SAATİ kullanılır: aynı saatler karşılaştırılır."""
    rows = m[["match_id", "stadium_id", "kickoff_local", "date"]].assign(kind="match", week_offset=0)
    if cd is not None:
        c = cd.merge(m[["match_id", "stadium_id", "kickoff_local"]], on="match_id", how="inner")
        c = c.assign(kind="control", date=pd.to_datetime(c.control_date).dt.normalize())
        rows = pd.concat([rows, c[rows.columns]], ignore_index=True)
    tod = rows.kickoff_local.dt.floor("h") - rows.kickoff_local.dt.normalize()
    ev = pd.concat([rows.assign(rel_hour=k, datetime_local=rows.date + tod + pd.Timedelta(hours=k)) for k in CURVE],
                   ignore_index=True)
    ev["window"] = ev.rel_hour.map(window_label)
    return ev


def build_match_windows(sh, m, cd, w, cal=None) -> pd.DataFrame:
    ev = event_hours(m, cd)
    ev = ev.merge(sh, on=["stadium_id", "datetime_local"], how="left")
    ev["n_cells_present"] = ev.n_cells_present.fillna(0)
    if w is not None:
        ev = ev.merge(w, on=["stadium_id", "datetime_local"], how="left")
    # Pencere kapsamı (rel -3..+3) ve geçerlilik
    inw = ev[ev.rel_hour.isin(list(WINDOW))]
    cov = (inw.groupby(["match_id", "kind", "date"])
              .apply(lambda g: g.n_cells_present.sum() / (g.n_panel_cells.max() * len(WINDOW)), include_groups=False)
              .rename("window_coverage").reset_index())
    ev = ev.merge(cov, on=["match_id", "kind", "date"], how="left")
    ev["valid"] = (ev.window_coverage >= MIN_WINDOW_COVERAGE).astype(int)
    # Kalite kontrolü için: o gün 5 stadyumda maç var mı, tatil/arife mi (kontrol günlerinde 0 olmalı)
    ev["any_match_day"] = ev.date.isin(set(m.date)).astype(int)
    if cal is not None:
        ev = ev.merge(cal[[c for c in ["date", "is_public_holiday", "is_arife", "curfew_hours"] if c in cal]],
                      on="date", how="left")
    return ev.sort_values(["match_id", "kind", "date", "rel_hour"]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 6) Hücre düzeyinde baseline ve maç etkisi (rehber bölüm 4: "baseline = kontrol günlerinin medyanı, hücre x rel_hour")
# ---------------------------------------------------------------------------
RING_GROUPS = {"r01": [0, 1], "r0": [0], "r1": [1], "r2": [2]}


def build_effects(tc, panel, m, cd):
    """Önce HÜCRE x rel_hour düzeyinde baseline (kontrol günlerinin medyanı) ve fark hesaplanır,
    sonra maç x pencere düzeyine ortalanır. Böylece eksik hücreler eşleşmiş kalır: bir hücre-saatin
    maç günü değeri ya da baseline'ı yoksa o hücre-saat iki taraftan da dışarıda kalır.

    Döndürür: (cells, eff_window, eff_hourly)
      cells        gün x hücre x rel_hour (veri olan satırlar)
      eff_window   maç x pencere (pre/during/post) x halka grubu
      eff_hourly   maç x rel_hour (-6..+6) x halka grubu (saatlik eğriler için)
    """
    keep = panel[panel.in_panel][["stadium_id", "geohash", "ring"]]
    d = tc.merge(keep, on=["stadium_id", "geohash", "ring"], how="inner")
    d = d[["stadium_id", "geohash", "ring", "datetime_local", "avg_speed"]]
    ev = event_hours(m, cd)
    cells = ev.merge(d, on=["stadium_id", "datetime_local"], how="inner")

    key = ["match_id", "geohash", "ring", "rel_hour"]
    ctrl = (cells[cells.kind == "control"].groupby(key).avg_speed
              .agg(baseline="median", n_ctrl="count").reset_index())
    mt = cells[cells.kind == "match"][key + ["avg_speed"]].rename(columns={"avg_speed": "match_speed"})
    e = mt.merge(ctrl, on=key, how="inner")
    e = e[e.n_ctrl >= 3]                     # baseline en az 3 kontrol günü değeriyle
    e["window"] = e.rel_hour.map(window_label)

    def agg(df, by):
        out = []
        for gname, rings in RING_GROUPS.items():
            g = df[df.ring.isin(rings)].groupby(by).agg(
                match_speed=("match_speed", "mean"), baseline=("baseline", "mean"),
                n_cell_hours=("match_speed", "size"), n_cells=("geohash", "nunique")).reset_index()
            g["ring_group"] = gname
            out.append(g)
        r = pd.concat(out, ignore_index=True)
        r["diff_kmh"] = r.match_speed - r.baseline
        r["diff_pct"] = (r.match_speed / r.baseline - 1) * 100
        return r

    attrs = m[["match_id", "stadium_id", "season", "kickoff_local", "is_derby", "fans_allowed",
               "overlap_same_day"]].copy()
    attrs["dow"] = attrs.kickoff_local.dt.day_of_week
    attrs["is_weekend"] = (attrs.dow >= 5).astype(int)
    attrs["eligible_h1"] = (attrs.overlap_same_day.fillna(0).astype(int) == 0).astype(int)
    nctl = cd.groupby("match_id").size().rename("n_control_days").reset_index()
    attrs = attrs.merge(nctl, on="match_id", how="left")

    eff_w = agg(e[e.window != "outside"], ["match_id", "window"]).merge(attrs, on="match_id", how="left")
    eff_h = agg(e, ["match_id", "rel_hour"]).merge(attrs, on="match_id", how="left")
    order_w = ["match_id", "stadium_id", "season", "kickoff_local", "window", "ring_group", "match_speed", "baseline",
               "diff_kmh", "diff_pct", "n_cell_hours", "n_cells", "n_control_days", "is_derby", "is_weekend", "dow",
               "fans_allowed", "overlap_same_day", "eligible_h1"]
    eff_w = eff_w[order_w].sort_values(["match_id", "ring_group", "window"]).reset_index(drop=True)
    eff_h = eff_h[[c if c != "window" else "rel_hour" for c in order_w]].sort_values(
        ["match_id", "ring_group", "rel_hour"]).reset_index(drop=True)
    return cells, eff_w, eff_h

# ---------------------------------------------------------------------------
# Komutlar
# ---------------------------------------------------------------------------
def cmd_panel(args):
    f = INTERIM / "traffic_cells.parquet"
    if not f.exists():
        sys.exit(f"{f} yok. Önce: python src/collect_ibb.py combine")
    tc = pd.read_parquet(f)
    panel = build_cell_panel(tc, args.min_share)
    panel.to_csv(INTERIM / "cell_panel.csv", index=False)

    print(f"Sabit hücre paneli (eşik: saatlerin en az %{args.min_share * 100:.0f}'i). Panelde / veride en az 1 saat görülen hücre:")
    summary = panel.groupby(["stadium_id", "ring"]).in_panel.agg(["sum", "size"])
    summary = summary["sum"].astype(str) + "/" + summary["size"].astype(str)
    print(summary.unstack().fillna("-").to_string())
    print("\nPanel dışında kalan, veri oranı %1'den yüksek hücreler:")
    out = panel[~panel.in_panel & (panel.share_hours > 0.01)]
    print(out[["stadium_id", "ring", "geohash", "share_hours", "median_speed"]].to_string(index=False) if len(out) else "  yok")
    shared = panel[panel.shared_with != ""]
    print(f"\nOrtak hücreler: {', '.join(sorted(shared.geohash.unique())) or 'yok'}")
    # Eşik duyarlılığı: panel hangi eşik aralığında değişmiyor?
    shares = sorted(panel.share_hours.unique())
    lo = max([x for x in shares if x < args.min_share], default=0)
    hi = min([x for x in shares if x >= args.min_share], default=1)
    print(f"Duyarlılık: eşik %{lo * 100:.1f}'in üstünde ve en fazla %{hi * 100:.1f} olduğu sürece panel birebir aynı.")

    sh = build_stadium_hourly(tc, panel)
    sh.to_parquet(INTERIM / "stadium_hourly.parquet", index=False)
    print(f"\nstadium_hourly.parquet: {len(sh):,} satır ({sh.stadium_id.nunique()} stadyum x "
          f"{sh.datetime_local.nunique():,} saat)")
    cov = sh.groupby("stadium_id").agg(panel_hucre=("n_panel_cells", "first"),
                                       ort_kapsam=("coverage", "mean"),
                                       veri_olmayan_saat=("n_cells_present", lambda s: int((s == 0).sum())))
    print(cov.round(3).to_string())


def cmd_wincov(args):
    sh = load_stadium_hourly()
    k = pd.Timestamp(args.kickoff)
    c = window_coverage(sh, args.stadium, k)
    s = sh[(sh.stadium_id == args.stadium) & sh.datetime_local.isin(window_hours(k))]
    print(s[["datetime_local", "n_cells_present", "n_panel_cells", "speed_r01"]].round({"speed_r01": 1}).to_string(index=False))
    print(f"\nPencere kapsamı: {c:.1%}  -> {'GEÇERLİ' if c >= MIN_WINDOW_COVERAGE else 'GEÇERSİZ'} "
          f"(eşik %{MIN_WINDOW_COVERAGE * 100:.0f})")


def cmd_merge(args):
    print("Okunuyor...")
    tc = pd.read_parquet(need("traffic_cells.parquet"))
    panel = pd.read_csv(need("cell_panel.csv"), dtype={"stadium_id": str, "geohash": str})
    m, w, cal = load_matches(), load_weather(), load_calendar()
    d = build_analysis_dataset(tc, panel, m, w, cal)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    d.to_parquet(PROCESSED / "analysis_dataset.parquet", index=False)
    n_m = d.match_id.nunique()
    print(f"analysis_dataset.parquet: {len(d):,} satır, {d.geohash.nunique()} hücre, "
          f"{d.datetime_local.min()} -> {d.datetime_local.max()}")
    print(f"  trafik verisi olan saatlerde işaretlenen maç: {n_m} / {len(m)}")


def cmd_events(args):
    print("Okunuyor...")
    sh = load_stadium_hourly()
    m = load_matches()
    f = INTERIM / "control_days.csv"
    cd = pd.read_csv(f, dtype={"match_id": str}) if f.exists() else None
    if cd is None:
        print("  ! control_days.csv yok: sadece maç günleri yazılıyor.")
    wf = INTERIM / "weather_hourly.csv"
    w = load_weather() if wf.exists() else None
    cal = load_calendar()
    ev = build_match_windows(sh, m, cd, w, cal)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    ev.to_parquet(PROCESSED / "match_windows.parquet", index=False)

    days = ev.drop_duplicates(["match_id", "kind", "date"])
    md = days[days.kind == "match"]
    print(f"match_windows.parquet: {len(ev):,} satır")
    print(f"  maç günü penceresi geçerli (kapsam >= %{MIN_WINDOW_COVERAGE * 100:.0f}): {int(md.valid.sum())} / {len(md)}")
    if cd is not None:
        nc = days[(days.kind == "control") & (days.valid == 1)].groupby("match_id").size()
        ok = md[(md.valid == 1) & md.match_id.map(nc).fillna(0).ge(3)]
        print(f"  en az 3 geçerli kontrol günü olan ve kendisi geçerli maç: {len(ok)} / {len(md)}")
        print("  stadyuma göre:", ok.stadium_id.value_counts().to_dict())
        cdays = days[days.kind == "control"]
        bad = int(cdays.any_match_day.sum())
        if cal is not None:
            bad_h = int((cdays.is_public_holiday.fillna(0).astype(bool) | cdays.is_arife.fillna(0).astype(bool)).sum())
        else:
            bad_h = 0
        print(f"  KALİTE: maç günü olan kontrol günü: {bad}, tatil/arife olan kontrol günü: {bad_h} (ikisi de 0 olmalı)")

        print("\nHücre düzeyinde baseline ve maç etkileri hesaplanıyor...")
        tc = pd.read_parquet(need("traffic_cells.parquet"))
        panel = pd.read_csv(need("cell_panel.csv"), dtype={"stadium_id": str, "geohash": str})
        cells, eff_w, eff_h = build_effects(tc, panel, m, cd)
        cells.to_parquet(PROCESSED / "match_windows_cells.parquet", index=False)
        eff_w.to_csv(PROCESSED / "match_effects.csv", index=False)
        eff_h.to_csv(PROCESSED / "match_effects_hourly.csv", index=False)
        main = eff_w[(eff_w.ring_group == "r01") & (eff_w.eligible_h1 == 1)]
        print(f"match_windows_cells.parquet: {len(cells):,} satır")
        print(f"match_effects.csv: {eff_w.match_id.nunique()} maç, H1 ana örneklem (overlap=0): {main.match_id.nunique()} maç")
        print("Ön bakış (TEST DEĞİL, sadece akıl kontrolü): halka 0-1, medyan fark")
        print(main.groupby("window")[["diff_kmh", "diff_pct"]].median().reindex(["pre", "during", "post"]).round(2).to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("panel"); p.set_defaults(fn=cmd_panel)
    p.add_argument("--min-share", type=float, default=MIN_SHARE)
    p = sp.add_parser("wincov"); p.set_defaults(fn=cmd_wincov)
    p.add_argument("--stadium", required=True); p.add_argument("--kickoff", required=True)
    p = sp.add_parser("merge"); p.set_defaults(fn=cmd_merge)
    p = sp.add_parser("events"); p.set_defaults(fn=cmd_events)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
