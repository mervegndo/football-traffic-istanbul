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

Bir sonraki adım (fikstür, hava, takvim ve kontrol günleri hazır olunca eklenecek):
  python src/build_dataset.py merge   -> data/processed/analysis_dataset.parquet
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("panel"); p.set_defaults(fn=cmd_panel)
    p.add_argument("--min-share", type=float, default=MIN_SHARE)
    p = sp.add_parser("wincov"); p.set_defaults(fn=cmd_wincov)
    p.add_argument("--stadium", required=True); p.add_argument("--kickoff", required=True)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
