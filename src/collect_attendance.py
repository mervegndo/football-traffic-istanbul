"""
collect_attendance.py - Maç başına seyirci sayısı (Wikipedia kulüp sezon sayfaları).

Çalıştırma (proje kökünden):
    python src/collect_attendance.py

Kaynak ve neden bu kaynak?
- TFF maç detay sayfalarında seyirci sayısı yok (kontrol edildi 24.11.2026, ör. macId=218977).
- FBref bot korumalı, Transfermarkt her sayfa için ayrı izin istiyor; ikisi de otomatik toplamaya uygun değil.
- İngilizce Wikipedia'daki kulüp sezon sayfaları (ör. "2023–24 Galatasaray S.K. season") her maç kutusunda
  `attendance = ...` alanı taşıyor ve çoğunlukla bir kaynağa (TFF / kulüp sitesi) bağlı.
- Sayfalar 24.11.2026'da tarayıcıdan okundu ve ham tablo data/external/attendance_wikipedia_2021_2025.csv
  olarak kaydedildi (events.csv ile aynı yöntem: collect_events.py). Bu script o tabloyu bizim maç
  listemize (matches.csv) bağlar. Wikipedia bulut ortamından erişilemediği için canlı indirme yok.

Toplama yöntemi (tarayıcıda yapılan):
- 5 sezon x Süper Lig'deki bütün kulüplerin sezon sayfası (`action=raw` ile wiki metni).
- Her "football box" şablonundan: tur (yalnız sayı olanlar = lig), ev sahibi, deplasman, skor, seyirci.
- Ev sahibi bizim 5 takımdan biri olan satırlar tutulur. Aynı maç birden çok sayfada varsa ilk değer
  alınır, farklı değerler `conflicting_values` sütununda saklanır (farklar çoğunlukla %2'nin altında).

Eşleştirme: (stadyum, sezon, rakip). Bir lig sezonunda her rakip bir kez deplasmana gelir, bu yüzden
anahtar tekildir. Tur numarası kullanılmaz (ertelenen maçlarda TFF haftası ile Wikipedia turu farklı).
2020-21 seyircisiz sezonda seyirci = 0 (fans_allowed = 0).

Çıktı: data/interim/attendance.csv (match_id, attendance, attendance_source, wiki_score, score_check)
"""
from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import INTERIM, ROOT  # noqa: E402

EXTERNAL = ROOT / "data" / "external" / "attendance_wikipedia_2021_2025.csv"

# Sıra önemli: "İSTANBUL BAŞAKŞEHİR" önce BAŞAKŞEHİR'e eşleşmeli, İSTANBULSPOR'a değil.
CLUB_KEYS = ["BASAKSEHIR", "ISTANBULSPOR", "ADANA", "ALANYA", "ALTAY", "ANTALYA", "KONYA", "HATAY", "KAYSERI",
             "BESIKTAS", "GIRESUN", "ERZURUM", "SIVAS", "KARAGUMRUK", "FENERBAHCE", "GALATASARAY", "GAZIANTEP",
             "GENCLERBIRLIGI", "GOZTEPE", "UMRANIYE", "MALATYA", "KASIMPASA", "ANKARAGUCU", "SAMSUN", "PENDIK",
             "BODRUM", "TRABZON", "DENIZLI", "RIZE", "EYUP"]


def club_key(name: str) -> str | None:
    s = unicodedata.normalize("NFKD", str(name).replace("ı", "i").replace("İ", "I")).encode("ascii", "ignore")
    s = s.decode().upper()
    for k in CLUB_KEYS:
        if k in s:
            return k
    return None


def season_key(s: str) -> str:
    return str(s).replace("–", "-")


def main():
    m = pd.read_csv(INTERIM / "matches.csv", dtype={"match_id": str})
    m = m[m.stadium_id.notna()].copy()
    m["away_key"] = m.away_team.map(club_key)
    w = pd.read_csv(EXTERNAL)
    w["season"] = w.season.map(season_key)
    w["away_key"] = w.away_team.map(club_key)
    w = w.rename(columns={"home_stadium": "stadium_id", "score": "wiki_score"})
    miss_key = m[m.away_key.isna()].away_team.unique().tolist() + w[w.away_key.isna()].away_team.unique().tolist()
    if miss_key:
        print("  ! kulüp anahtarı bulunamayan isimler:", miss_key)

    x = m.merge(w[["stadium_id", "season", "away_key", "attendance", "wiki_score", "source_pages",
                   "conflicting_values"]], on=["stadium_id", "season", "away_key"], how="left")
    # Skor kontrolü: Wikipedia skoru TFF skoruyla aynı mı? (yanlış eşleşmeyi yakalar)
    tff_score = x.home_goals.astype("Int64").astype(str) + "–" + x.away_goals.astype("Int64").astype(str)
    x["score_check"] = (x.wiki_score.str.extract(r"(\d+–\d+)")[0] == tff_score).astype("boolean")
    x.loc[x.wiki_score.isna(), "score_check"] = pd.NA

    x["attendance_source"] = "wikipedia"
    x.loc[x.attendance.isna(), "attendance_source"] = "missing"
    nofans = x.fans_allowed == 0
    x.loc[nofans, "attendance"] = 0
    x.loc[nofans, "attendance_source"] = "no_fans_2020_21"
    # Skoru tutmayan eşleşme güvenilmez: seyirciyi boş bırak
    bad = x.score_check.eq(False) & ~nofans
    x.loc[bad, "attendance"] = float("nan")
    x.loc[bad, "attendance_source"] = "score_mismatch"

    out = x[["match_id", "stadium_id", "season", "kickoff_local", "home_team", "away_team", "home_goals",
             "away_goals", "attendance", "attendance_source", "wiki_score", "score_check", "source_pages",
             "conflicting_values"]]
    out.to_csv(INTERIM / "attendance.csv", index=False)

    print("Seyirci verisi kapsamı (maç sayısı):")
    tab = out.assign(has=out.attendance_source.eq("wikipedia")).groupby(["stadium_id", "season"]).agg(
        n=("match_id", "size"), with_attendance=("has", "sum"))
    print(tab.to_string())
    print(f"\nToplam: {int(out.attendance_source.eq('wikipedia').sum())} seyircili maçta sayı var, "
          f"{int(out.attendance_source.eq('missing').sum())} eksik, "
          f"{int(out.attendance_source.eq('score_mismatch').sum())} skor uyuşmazlığı.")
    print("Kaydedildi:", INTERIM / "attendance.csv")


if __name__ == "__main__":
    main()
