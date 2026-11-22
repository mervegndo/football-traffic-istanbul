"""Faz 2 takvim değişkenleri: okul tatilleri, Ramazan ve iftar saati.

Çalıştırma (proje kökünden):  python src/collect_calendar_faz2.py
Çıktı: data/interim/calendar_faz2.csv   (gün başına bir satır, 01.08.2020 - 31.01.2025)

Sütunlar
  date              gün (Europe/Istanbul yerel tarih)
  school_holiday    1 = MEB takvimine göre okullar tatil (yaz, ara tatil, yarıyıl). Hafta sonları da
                    tatil aralığının içindeyse 1 olur. Hafta sonu kendi başına 0'dır (o etki hafta günü
                    sabit etkisi ile zaten modelde).
  school_period     o günün dönem adı (ör. "2022-23 yarıyıl + deprem uzatması"), sadece okunabilirlik için
  ramadan           1 = Ramazan ayı (ilk oruç günü ... arife günü dahil)
  iftar_local       Ramazan günlerinde iftar saati (HH:MM). İstanbul gün batımı + Diyanet temkini.

Kurallar
- Tarihler kodun içinde sabit (curfews.csv'de olduğu gibi). Her aralığın kaynağı SOURCES sözlüğünde ve
  docs/CALENDAR_SOURCES_FAZ2.md dosyasında. Kod internete bağlanmaz.
- MEB takvimi ulusaldır; İstanbul Valiliği ayrı bir değişiklik yapmadıysa İstanbul'da da aynıdır.
  İstanbul deprem bölgesindeki 10 ilden biri değil, bu yüzden 2023 yarıyılı 17.02.2023'e kadar sürdü.
- 2020-21 öğretim yılının büyük kısmı uzaktan eğitimle geçti. Tatil tarihleri yine resmi takvimden
  kodlanır ama bu yıl için okul tatili etkisinin zayıf olması beklenir (raporda yazılır).
- İftar saati = gün batımı (NOAA güneş formülü, İstanbul 41.0082 K, 28.9784 D) + IFTAR_TEMKIN_MIN dakika.
  Modelde saat kutusu (ör. 19:00-20:00) kullanıldığı için birkaç dakikalık fark sonucu değiştirmez.
"""

from __future__ import annotations

import argparse
import math
from datetime import date, datetime, timedelta
from pathlib import Path

from collect_calendar import write_csv

ROOT = Path(__file__).resolve().parents[1]
START = date(2020, 8, 1)
END = date(2025, 1, 31)
FIELDS = ("date", "school_holiday", "school_period", "ramadan", "iftar_local")

ISTANBUL_LAT, ISTANBUL_LON, UTC_OFFSET_H = 41.0082, 28.9784, 3   # 2016'dan beri sabit UTC+3
IFTAR_TEMKIN_MIN = 7   # Diyanet akşam vakti için gün batımına birkaç dakika temkin ekler (yaklaşık)

SOURCES = {
    "meb_2020": "https://www.meb.gov.tr/ara-tatilin-ardindan-ders-zili-23-kasim-pazartesi-gunu-uzaktan-egitimle-caliyor/haber/22007/tr",
    "meb_2020_takvim": "https://www.milliyet.com.tr/galeri/okullar-ne-zaman-kapanacak-meb-2020-2021-egitim-ogretim-yili-takvimi-6363482",
    "meb_2021": "https://www.trthaber.com/haber/guncel/yariyil-tatili-ne-zaman-okullar-ne-zaman-kapanacak-2021-2022-egitim-ogretim-yili-takvimi-639543.html",
    "meb_2022": "https://www.turkedebiyati.org/?p=20730",
    "deprem_2023": "https://www.sozcu.com.tr/2023/egitim/depremin-ardindan-71-ilde-ikinci-donemin-ilk-zili-yarin-calacak-7596605/",
    "meb_2023": "https://kirklareli.meb.gov.tr/meb_iys_dosyalar/2023_08/18101216_2023-2024_CalYYma_Takvimi.pdf",
    "meb_2024": "https://www.turkedebiyati.org/2024-2025-meb-calisma-is-gunu-takvimi/",
    "ramazan_2021": "https://www.trthaber.com/haber/guncel/ramazan-ne-zaman-basliyor-2021-ramazan-bayrami-2021-ne-zaman-543068.html",
    "ramazan_2022": "https://www.cnnturk.com/yasam/bu-yil-ramazan-ayi-ne-zaman-basliyor-diyanet-2022-ramazan-baslangici-hangi-gun-1760119",
    "ramazan_2023": "https://www.cnnturk.com/yasam/2023-ramazan-baslangici-ilk-oruc-ne-zaman-diyanet-dini-gunler-takvimi-2023",
    "ramazan_2024": "https://www.haberturk.com/ilk-oruc-ne-zaman-tutulacak-2024-ramazan-ne-zaman-basliyor-diyanet-isleri-dini-gunler-takvimi-3663658",
}

# Okulların KAPALI olduğu aralıklar (ilk ve son gün dahil). Yaz tatili: son ders gününün ertesi günü
# başlar, yeni yılın ilk ders gününden önceki gün biter.
SCHOOL_BREAKS = (
    ("2020-08-01", "2020-08-30", "2020 yaz tatili (sonu)", "meb_2020_takvim"),
    ("2020-11-14", "2020-11-22", "2020-21 1. ara tatil", "meb_2020"),
    ("2021-01-23", "2021-02-07", "2020-21 yarıyıl", "meb_2020"),
    ("2021-04-10", "2021-04-18", "2020-21 2. ara tatil", "meb_2020_takvim"),
    ("2021-06-19", "2021-09-05", "2021 yaz tatili", "meb_2021"),
    ("2021-11-13", "2021-11-21", "2021-22 1. ara tatil", "meb_2021"),
    ("2022-01-22", "2022-02-06", "2021-22 yarıyıl", "meb_2021"),
    ("2022-04-09", "2022-04-17", "2021-22 2. ara tatil", "meb_2021"),
    ("2022-06-18", "2022-09-11", "2022 yaz tatili", "meb_2022"),
    ("2022-11-12", "2022-11-20", "2022-23 1. ara tatil", "meb_2022"),
    ("2023-01-21", "2023-02-19", "2022-23 yarıyıl + deprem uzatması", "deprem_2023"),
    ("2023-04-15", "2023-04-23", "2022-23 2. ara tatil (+ Ramazan Bayramı)", "meb_2022"),
    ("2023-06-17", "2023-09-10", "2023 yaz tatili", "meb_2023"),
    ("2023-11-11", "2023-11-19", "2023-24 1. ara tatil", "meb_2023"),
    ("2024-01-20", "2024-02-04", "2023-24 yarıyıl", "meb_2023"),
    ("2024-04-06", "2024-04-14", "2023-24 2. ara tatil (+ Ramazan Bayramı)", "meb_2023"),
    ("2024-06-15", "2024-09-08", "2024 yaz tatili", "meb_2024"),
    ("2024-11-09", "2024-11-17", "2024-25 1. ara tatil", "meb_2024"),
    ("2025-01-18", "2025-02-02", "2024-25 yarıyıl", "meb_2024"),
)

# Ramazan: ilk oruç günü ... arife (son oruç günü), ikisi de dahil. 2020 ve 2025 Ramazanları analiz
# dönemi (Ağu 2020 - Oca 2025) dışında kalıyor. Arife tarihleri calendar.csv'deki holidays paketiyle
# aynı olmalı; main() bunu kontrol eder.
RAMADAN = (
    ("2021-04-13", "2021-05-12", "ramazan_2021"),
    ("2022-04-02", "2022-05-01", "ramazan_2022"),
    ("2023-03-23", "2023-04-20", "ramazan_2023"),
    ("2024-03-11", "2024-04-09", "ramazan_2024"),
)


def sunset_local(day: date, lat: float = ISTANBUL_LAT, lon: float = ISTANBUL_LON) -> datetime:
    """NOAA'nın basitleştirilmiş güneş konumu formülüyle gün batımı (yerel saat, dakika hassasiyetinde).

    Adımlar: yılın gününden güneşin sapma açısı (decl) ve zaman denklemi (eqtime) bulunur, sonra
    güneşin ufkun 0.833 derece altına indiği saat açısı hesaplanır. Doğruluğu birkaç dakikadır.
    """
    n = day.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)  # gün için 12:00 civarı yeterli
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                       - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    phi = math.radians(lat)
    cos_ha = (math.cos(math.radians(90.833)) / (math.cos(phi) * math.cos(decl))
              - math.tan(phi) * math.tan(decl))
    ha = math.degrees(math.acos(cos_ha))
    minutes_utc = 720 - 4 * (lon - ha) - eqtime        # gün batımı, UTC dakika
    minutes_local = minutes_utc + 60 * UTC_OFFSET_H
    return datetime.combine(day, datetime.min.time()) + timedelta(minutes=round(minutes_local))


def expand(ranges):
    out = {}
    for row in ranges:
        lo, hi = date.fromisoformat(row[0]), date.fromisoformat(row[1])
        d = lo
        while d <= hi:
            out[d] = row
            d += timedelta(days=1)
    return out


def build(start: date = START, end: date = END) -> list[dict]:
    school, ramadan = expand(SCHOOL_BREAKS), expand(RAMADAN)
    rows, d = [], start
    while d <= end:
        s = school.get(d)
        iftar = ""
        if d in ramadan:
            iftar = (sunset_local(d) + timedelta(minutes=IFTAR_TEMKIN_MIN)).strftime("%H:%M")
        rows.append({"date": d.isoformat(), "school_holiday": int(s is not None),
                     "school_period": s[2] if s else "", "ramadan": int(d in ramadan), "iftar_local": iftar})
        d += timedelta(days=1)
    return rows


def check_against_calendar(rows: list[dict], calendar_csv: Path) -> None:
    """Ramazan'ın son günü holidays paketindeki Ramazan Bayramı arifesiyle aynı mı? Değilse dur."""
    if not calendar_csv.exists():
        print("  ! calendar.csv yok, arife kontrolü atlandı")
        return
    import pandas as pd
    cal = pd.read_csv(calendar_csv)
    arife = set(cal.loc[(cal.is_arife == 1) & cal.holiday_name.fillna("").str.contains("Ramazan"), "date"])
    for _, last, _ in RAMADAN:
        if last not in arife:
            raise ValueError(f"Ramazan son günü {last} calendar.csv'deki Ramazan arifesi değil")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=ROOT / "data")
    args = ap.parse_args()
    rows = build()
    check_against_calendar(rows, args.data_dir / "interim" / "calendar.csv")
    write_csv(args.data_dir / "interim" / "calendar_faz2.csv", rows, FIELDS)
    print(f"calendar_faz2.csv: {len(rows)} gün, okul tatili {sum(r['school_holiday'] for r in rows)} gün, "
          f"Ramazan {sum(r['ramadan'] for r in rows)} gün")
    first = [r for r in rows if r["ramadan"]][:1]
    if first:
        print(f"  örnek: {first[0]['date']} iftar {first[0]['iftar_local']}")


if __name__ == "__main__":
    main()
