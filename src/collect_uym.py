r"""
collect_uym.py - İBB Ulaşım Yönetim Merkezi (UYM) trafik duyurularını yeniden indirir (isteğe bağlı).

Çalıştırma (proje kökünden, .venv aktifken):
    python src/collect_uym.py              # indirir, data/interim/uym_indirilen.csv'ye yazar, anlık görüntüyle karşılaştırır
    python src/collect_uym.py --replace    # anlık görüntüyü (data/external/uym_duyurular_2020_2025.csv) yenisiyle değiştirir

Neden "anlık görüntü"?
  Analiz (model_closures.py) data/external/uym_duyurular_2020_2025.csv dosyasını okur. Bu dosya 27.11.2026'da
  portalın datastore API'sinden aynı filtrelerle alındı. İBB veri setini her ay güncelliyor; eski kayıtlar
  düzeltilebilir. Sonuçların tekrar üretilebilmesi için analiz sabit bir dosyaya dayanıyor. Bu script aynı
  sorguyu yeniden yapar ve farkları gösterir; --replace vermedikçe anlık görüntüye dokunmaz.

Kaynak: https://data.ibb.gov.tr/dataset/ulasim-yonetim-merkezi-trafik-duyurulari-verisi
  ("Ulaşım Yönetim Merkezi Trafik Duyuruları Verisi", 2013'ten beri ~264 bin duyuru)
Filtreler (anlık görüntüyle aynı):
  - 5 duyuru türü: Yolun Trafiğe Kapanması, Etkinlik (Geçit, koşu, miting vb.), Kontrollü Kapama (Protokol), Haber, Diğer
    (kaza, araç arızası, rutin bakım gibi on binlerce kayıtlık türler alınmaz)
  - başlangıç 01.07.2020 - 31.01.2025 (İBB trafik verisinin dönemi, +1 ay önce)
  - 5 stadyumdan birine en çok 4 km uzaklık (collect_ibb.STADIUMS)
  - başlıkta boşluklar teke indirilir, ilk 140 karakter saklanır (kesilen yerde kalan sondaki boşluk atılır)
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_ibb import INTERIM, ROOT, STADIUMS, http_get  # noqa: E402

API = "https://data.ibb.gov.tr/api/3/action/datastore_search"
RESOURCE_ID = "1c043914-8a76-4793-bae9-c60a68c7d389"
TYPES = ["Yolun Trafiğe Kapanması", "Etkinlik (Geçit, koşu, miting vb.)", "Kontrollü Kapama (Protokol)", "Haber",
         "Diğer"]
START, END = "2020-07-01", "2025-02-01"
MAX_KM = 4.0
PAGE = 5000
SNAPSHOT = ROOT / "data" / "external" / "uym_duyurular_2020_2025.csv"
OUT = INTERIM / "uym_indirilen.csv"
COLS = ["announcement_id", "type", "start_local", "end_local", "latitude", "longitude", "title"]


def km(a, b) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def fetch_type(t: str) -> list[dict]:
    rows, offset = [], 0
    while True:
        r = http_get(API, params={"resource_id": RESOURCE_ID, "limit": PAGE, "offset": offset,
                                  "filters": json.dumps({"announcement_type_desc": t}, ensure_ascii=False)},
                     timeout=(15, 120))
        res = r.json()["result"]
        recs = res["records"]
        rows += recs
        offset += len(recs)
        if len(recs) < PAGE:
            print(f"  {t}: {len(rows):,} kayıt (portal toplamı {res.get('total', '?')})")
            return rows


def tidy(rows: list[dict]) -> pd.DataFrame:
    d = pd.DataFrame(rows)
    d = d.rename(columns={"announcement_type_desc": "type", "announcement_starting_datetime": "start_local",
                          "announcement_ending_datetime": "end_local", "announcement_title": "title"})
    d["start_local"] = pd.to_datetime(d.start_local)
    d["end_local"] = pd.to_datetime(d.end_local)
    d = d[(d.start_local >= START) & (d.start_local < END)]
    d = d.dropna(subset=["latitude", "longitude"])
    d["latitude"], d["longitude"] = d.latitude.astype(float), d.longitude.astype(float)
    near = [min(km((a, b), xy) for xy in STADIUMS.values()) <= MAX_KM for a, b in zip(d.latitude, d.longitude)]
    d = d[near].copy()
    d["title"] = d.title.fillna("").map(lambda s: " ".join(str(s).split())[:140].rstrip())
    d["announcement_id"] = d.announcement_id.astype(int)
    return d[COLS].sort_values(["start_local", "announcement_id"]).reset_index(drop=True)


def compare(new: pd.DataFrame, old: pd.DataFrame) -> dict:
    a, b = set(old.announcement_id), set(new.announcement_id)
    both = old.merge(new, on="announcement_id", suffixes=("_old", "_new"))
    changed = {c: int((both[f"{c}_old"].astype(str) != both[f"{c}_new"].astype(str)).sum())
               for c in COLS if c != "announcement_id"}
    return dict(snapshot=len(old), downloaded=len(new), only_in_snapshot=len(a - b), only_in_download=len(b - a),
                changed_fields=changed)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--replace", action="store_true", help="anlık görüntüyü indirilenle değiştir")
    args = ap.parse_args()
    print("UYM duyuruları indiriliyor (data.ibb.gov.tr)...")
    rows = []
    for t in TYPES:
        rows += fetch_type(t)
    new = tidy(rows)
    INTERIM.mkdir(parents=True, exist_ok=True)
    new.to_csv(OUT, index=False)
    print(f"Dönem ve 4 km filtresinden sonra: {len(new)} duyuru -> {OUT.relative_to(ROOT)}")
    if SNAPSHOT.exists():
        old = pd.read_csv(SNAPSHOT, parse_dates=["start_local", "end_local"])
        new2 = pd.read_csv(OUT, parse_dates=["start_local", "end_local"])
        c = compare(new2, old)
        print("Anlık görüntüyle karşılaştırma:", json.dumps(c, ensure_ascii=False))
        if c["only_in_snapshot"] == c["only_in_download"] == 0 and not any(c["changed_fields"].values()):
            print("AYNI: anlık görüntü güncel.")
    if args.replace:
        new.to_csv(SNAPSHOT, index=False)
        print(f"Anlık görüntü değiştirildi: {SNAPSHOT.relative_to(ROOT)}. model_closures.py'yi yeniden çalıştırın.")


if __name__ == "__main__":
    main()
