r"""
collect_rail.py - Stadyumlara yakın raylı sistem istasyonlarının GÜNLÜK yolcu sayılarını İBB Açık Veri'den indirir.

Çalıştırma (proje kökünden, .venv aktifken):
    python src/collect_rail.py              # anlık görüntü yoksa oluşturur; varsa indirip karşılaştırır
    python src/collect_rail.py --replace    # anlık görüntüyü yenisiyle değiştirir

Kaynak: https://data.ibb.gov.tr/dataset/rayli-sistemler-istasyon-bazli-yolcu-ve-yolculuk-sayilari
  ("Raylı Sistemler İstasyon Bazlı Yolcu ve Yolculuk Sayıları", her yıl için bir dosya, 2021-2025)
  passage_cnt  = istasyondaki turnike geçişi (kartın her basılışı; bir kişi aktarmada iki kez sayılabilir)
  passanger_cnt = o gün istasyondan geçen farklı kart sayısı
  Sadece GİRİŞLER sayılır (Türkiye'de raylı sistemde çıkışta kart basılmaz). Veri günlük, saatlik değil.

Neden "anlık görüntü"? (collect_uym.py ile aynı mantık)
  Analiz (model_rail.py) data/external/rail_istasyon_gunluk_2021_2025.csv dosyasını okur. İBB dosyaları
  güncelleyebilir; sonuçların tekrar üretilebilmesi için analiz sabit bir dosyaya dayanır.

Neler alınıyor?
  Her stadyuma en yakın raylı sistem istasyonları (STATIONS). İstasyon kodu (station_number) yıllar boyunca aynı;
  istasyon adları 2022-2023 dosyalarında bozuk karakterli olduğu için adları buradaki tablodan veriyoruz.
  2021 ve 2024 dosyalarında satırlar turnike (terminal) düzeyinde, diğer yıllarda istasyon düzeyinde; hepsini
  gün x istasyon x hat düzeyinde topluyoruz.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_ibb import INTERIM, ROOT, http_get  # noqa: E402

API = "https://data.ibb.gov.tr/api/3/action/datastore_search"
RESOURCES = {  # yıl -> CKAN resource id
    2021: "604776d6-e99f-469c-bf25-25ccadc5e89b",
    2022: "5c2b78fc-3b68-4722-844f-3051c358a13f",
    2023: "5de4fee9-4b31-45f3-bb8d-f566e6a302af",
    2024: "6028373f-6bcf-45a9-95a3-f3f741b4b55e",
    2025: "cce8e138-686a-4b8d-bac0-c2a0ab294a6e",
}
# station_number -> (stadyum, grup, ana grup mu?, istasyon adı, stadyuma uzaklık km)
# Uzaklıklar: İBB dosyasındaki istasyon koordinatıyla collect_ibb.STADIUMS arasında (27.11.2026).
STATIONS = {
    "ST1-ST1": ("GS", "GS_seyrantepe", True, "Seyrantepe 1 Batı (M2)", 0.45),
    "ST2-ST2": ("GS", "GS_seyrantepe", True, "Seyrantepe 2 Doğu (M2)", 0.45),
    "ST3-ST3": ("GS", "GS_seyrantepe", True, "Seyrantepe 3 Stad Girişi (M2)", 0.45),
    "LYS-LYS": ("GS", "GS_sanayi", False, "Sanayi Mah. Güney (M2)", 1.54),
    "L1S-L1S": ("GS", "GS_sanayi", False, "Sanayi Mah. Kuzey (M2)", 1.54),
    "SCM-MR1": ("FB", "FB_sogutlucesme", True, "Söğütlüçeşme (Marmaray)", 0.56),
    "SCM-MR2": ("FB", "FB_sogutlucesme", True, "Söğütlüçeşme (Marmaray)", 0.56),
    "KAD-KD1": ("FB", "FB_kadikoy", False, "Kadıköy Doğu (M4)", 1.22),
    "KAD-KD2": ("FB", "FB_kadikoy", False, "Kadıköy Batı (M4)", 1.31),
    "AYC-AY1": ("FB", "FB_ayrilikcesme", False, "Ayrılıkçeşme (M4)", 1.46),
    "AYC-MR1": ("FB", "FB_ayrilikcesme", False, "Ayrılıkçeşmesi (Marmaray)", 1.56),
    "KTS-KTA": ("BJK", "BJK_kabatas", True, "Kabataş (T1)", 0.55),
    "KTS-KTT": ("BJK", "BJK_kabatas", True, "Kabataş 2 (T1)", 0.60),
    "KTS-TKS": ("BJK", "BJK_kabatas", True, "Kabataş (F1 füniküler)", 0.60),
    "TAK-KBT": ("BJK", "BJK_taksim", False, "Taksim (F1 füniküler)", 0.70),
    "TAK-TAK": ("BJK", "BJK_taksim", False, "Taksim Güney (M2)", 0.74),
    "MCK-MCK": ("BJK", "BJK_macka", False, "Maçka (TF1 teleferik)", 0.62),
    "SSH-SSH": ("KAS", "KAS_sishane", True, "Şişhane Güney (M2)", 0.49),
    "S1H-S1H": ("KAS", "KAS_sishane", True, "Şişhane Kuzey (M2)", 0.49),
    "TBO-TBO": ("KAS", "KAS_sishane", True, "Beyoğlu (Tünel)", 0.50),
    "MTK-MTK": ("IBFK", "IBFK_m3", True, "Metrokent (M3)", 1.78),
    "ONR-ONR": ("IBFK", "IBFK_m3", True, "Onurkent (M3)", 1.79),
}
PAGE = 32000
SNAPSHOT = ROOT / "data" / "external" / "rail_istasyon_gunluk_2021_2025.csv"
OUT = INTERIM / "rail_indirilen.csv"
COLS = ["date", "station_number", "line", "passages", "passengers"]


def fetch_year(year: int, rid: str) -> list[dict]:
    rows, offset = [], 0
    filters = json.dumps({"station_number": list(STATIONS)}, ensure_ascii=False)
    fields = "station_number,line,transaction_year,transaction_month,transaction_day,passage_cnt,passanger_cnt"
    while True:
        r = http_get(API, params={"resource_id": rid, "filters": filters, "fields": fields, "limit": PAGE,
                                  "offset": offset}, timeout=(15, 120))
        res = r.json()["result"]
        recs = res["records"]
        rows += recs
        offset += len(recs)
        if len(recs) < PAGE:
            print(f"  {year}: {len(rows):,} satır (portal toplamı {res.get('total', '?')})")
            return rows


def _to_int(v) -> int:
    s = "".join(ch for ch in str(v) if ch.isdigit())
    return int(s) if s else 0


def tidy(rows: list[dict]) -> pd.DataFrame:
    d = pd.DataFrame(rows)
    d = d[d.station_number.isin(STATIONS)].copy()
    d["date"] = pd.to_datetime(dict(year=d.transaction_year.astype(int), month=d.transaction_month.astype(int),
                                    day=d.transaction_day.astype(int)))
    d["passages"] = d.passage_cnt.map(_to_int)
    d["passengers"] = d.passanger_cnt.map(_to_int)
    d["line"] = d.line.fillna("").astype(str).str.strip()
    # turnike düzeyindeki yıllar istasyon düzeyine toplanır
    d = d.groupby(["date", "station_number", "line"], as_index=False)[["passages", "passengers"]].sum()
    d["date"] = d.date.dt.strftime("%Y-%m-%d")
    return d[COLS].sort_values(["date", "station_number", "line"]).reset_index(drop=True)


def compare(new: pd.DataFrame, old: pd.DataFrame) -> dict:
    key = ["date", "station_number", "line"]
    both = old.merge(new, on=key, how="outer", suffixes=("_old", "_new"), indicator=True)
    inner = both[both._merge == "both"]
    return dict(snapshot=len(old), downloaded=len(new),
                only_in_snapshot=int((both._merge == "left_only").sum()),
                only_in_download=int((both._merge == "right_only").sum()),
                changed_passages=int((inner.passages_old != inner.passages_new).sum()),
                changed_passengers=int((inner.passengers_old != inner.passengers_new).sum()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--replace", action="store_true", help="anlık görüntüyü indirilenle değiştir")
    args = ap.parse_args()
    print("Raylı sistem istasyon yolcu sayıları indiriliyor (data.ibb.gov.tr)...")
    rows = []
    for year, rid in RESOURCES.items():
        rows += fetch_year(year, rid)
    new = tidy(rows)
    INTERIM.mkdir(parents=True, exist_ok=True)
    new.to_csv(OUT, index=False)
    per = new.groupby("station_number").date.agg(["min", "max", "count"])
    print(f"{len(new):,} satır, {new.station_number.nunique()} istasyon, {new.date.min()} - {new.date.max()} "
          f"-> {OUT.relative_to(ROOT)}")
    missing = sorted(set(STATIONS) - set(per.index))
    if missing:
        print("UYARI: verisi gelmeyen istasyon:", ", ".join(missing))
    if not SNAPSHOT.exists():
        SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
        new.to_csv(SNAPSHOT, index=False)
        print(f"Anlık görüntü yoktu, oluşturuldu: {SNAPSHOT.relative_to(ROOT)}")
        return
    old = pd.read_csv(SNAPSHOT)
    new2 = pd.read_csv(OUT)
    c = compare(new2, old)
    print("Anlık görüntüyle karşılaştırma:", json.dumps(c, ensure_ascii=False))
    if c["only_in_snapshot"] == c["only_in_download"] == c["changed_passages"] == c["changed_passengers"] == 0:
        print("AYNI: anlık görüntü güncel.")
    if args.replace:
        new.to_csv(SNAPSHOT, index=False)
        print(f"Anlık görüntü değiştirildi: {SNAPSHOT.relative_to(ROOT)}. model_rail.py'yi yeniden çalıştırın.")


if __name__ == "__main__":
    main()
