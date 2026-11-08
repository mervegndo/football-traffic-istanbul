"""Build Turkish holidays and verified general COVID curfews for Istanbul.

Run from the project root: python src/collect_calendar.py
Dates and interval endpoints are naive Europe/Istanbul local times, as in the guide.
Curfew intervals include their start and exclude their end. Sources: docs/CALENDAR_SOURCES.md.
"""

from __future__ import annotations

import argparse
import csv
from datetime import date, datetime, time, timedelta
from pathlib import Path

import holidays
from holidays.constants import HALF_DAY, PUBLIC

ROOT = Path(__file__).resolve().parents[1]
START = date(2020, 8, 1)
END = date(2025, 1, 31)
DAY = timedelta(days=1)
CALENDAR_FIELDS = ("date", "is_public_holiday", "holiday_name", "is_arife", "curfew_hours")
CURFEW_FIELDS = ("start_local", "end_local", "scope", "description", "source")

SOURCES = {
    "november": "https://izmo.tr/media/dbe19a93-c5c8-48b8-a508-3642cc0e7669/JpOLZQ/2020/Covid_18.11.2020.pdf?download=false",
    "december": "https://cdn.istanbul.edu.tr/FileHandler2.ashx?f=sokaga-cikma-kisitlamalari.pdf",
    "new_year": "https://www.icisleri.gov.tr/kurumlar/icisleri.gov.tr/IcSite/illeridaresi/Haberler/Covid-19/GENELGE-SIKCA-SORULAN-SORULAR-30122020.pdf",
    "march_2": "https://icisleri.gov.tr/koronavirus-ile-mucadelede-kontrollu-normallesme-sureci",
    "march_30": "https://www.siviltoplum.gov.tr/afyonkarahisar/81-il-valiligine-koronavirus-tedbirlerinin-gozden-gecirilmesi-genelgesi-gonderildi",
    "april_14": "https://cdn.istanbul.edu.tr/FileHandler2.ashx?f=kismi-kapanmatedbirleri-4.pdf",
    "april_23": "https://www.bursa.gov.tr/il-hifzissihha-kurul-karari-2021-27",
    "full_lockdown": "https://www.icisleri.gov.tr/kurumlar/icisleri.gov.tr/icerikYonetimi/haberler/2021/04/Gorev-Belgesi-Duzenlenmesi.pdf",
    "may_17": "https://iesob.tr/uploads/dosyalar/genelgeler/1664.pdf",
    "june": "https://incesusmtio.meb.k12.tr/meb_iys_dosyalar/68/01/704500/dosyalar/2021_06/01110527_Haziran_AyY_NormalleYme.pdf",
}

# Each regime is bounded by its official change date; early-morning hours stay in the previous regime.
REGIMES = (
    ("2020-12-01 21:00", "2021-03-02 05:00", 21, "friday", "december"),
    ("2021-03-02 05:00", "2021-03-30 05:00", 21, "saturday", "march_2"),
    ("2021-03-30 05:00", "2021-04-14 19:00", 21, "friday", "march_30"),
    ("2021-04-14 19:00", "2021-04-29 19:00", 19, "friday", "april_14"),
    ("2021-05-17 05:00", "2021-06-01 05:00", 21, "friday", "may_17"),
    ("2021-06-01 05:00", "2021-07-01 05:00", 22, "saturday", "june"),
)


def days_between(start: date, end: date):
    while start <= end:
        yield start
        start += DAY


def build_curfews(start: date = START, end: date = END) -> list[dict]:
    """Expand verified policy rules and merge overlapping restrictions without counting hours twice."""
    intervals = []

    def add(left: datetime, right: datetime, description: str, source: str):
        left = max(left, datetime.combine(start, time.min))
        right = min(right, datetime.combine(end + DAY, time.min))
        if left < right:
            intervals.append({"start": left, "end": right,
                              "descriptions": {description}, "sources": {source}})

    # The first two weekends had Saturday-night and Sunday-night restrictions only.
    for saturday in (date(2020, 11, 21), date(2020, 11, 28)):
        add(datetime.combine(saturday, time(20)), datetime.combine(saturday + DAY, time(10)),
            "Kasım 2020: Cumartesi 20:00–Pazar 10:00", SOURCES["november"])
        add(datetime.combine(saturday + DAY, time(20)), datetime.combine(saturday + 2 * DAY, time(5)),
            "Kasım 2020: Pazar 20:00–Pazartesi 05:00", SOURCES["november"])

    for lower, upper, hour, weekend, source_key in REGIMES:
        lower, upper = datetime.fromisoformat(lower), datetime.fromisoformat(upper)
        weekend_day = 4 if weekend == "friday" else 5
        for day in days_between(lower.date(), upper.date()):
            weekday = day.weekday()
            if weekday > weekend_day:
                continue
            left = max(datetime.combine(day, time(hour)), lower)
            duration = 7 - weekday if weekday == weekend_day else 1
            right = min(datetime.combine(day + duration * DAY, time(5)), upper)
            if left < right:
                add(left, right, f"{lower:%d.%m.%Y} düzenlemesi: genel gece/hafta sonu kısıtlaması", SOURCES[source_key])

    for lower, upper, key, description in (
        ("2020-12-31 21:00", "2021-01-04 05:00", "new_year", "Yılbaşı kesintisiz genel kısıtlaması"),
        ("2021-04-22 19:00", "2021-04-26 05:00", "april_23", "23 Nisan kesintisiz genel kısıtlaması"),
        ("2021-04-29 19:00", "2021-05-17 05:00", "full_lockdown", "Tam kapanma"),
    ):
        add(datetime.fromisoformat(lower), datetime.fromisoformat(upper), description, SOURCES[key])

    merged = []
    for current in sorted(intervals, key=lambda r: (r["start"], r["end"])):
        if merged and current["start"] <= merged[-1]["end"]:
            previous = merged[-1]
            previous["end"] = max(previous["end"], current["end"])
            previous["descriptions"].update(current["descriptions"])
            previous["sources"].update(current["sources"])
        else:
            merged.append(current)
    return [
        {"start_local": row["start"].isoformat(sep=" "),
         "end_local": row["end"].isoformat(sep=" "), "scope": "genel",
         "description": "; ".join(sorted(row["descriptions"])),
         "source": " | ".join(sorted(row["sources"]))}
        for row in merged
    ]


def general_intervals(rows: list[dict]) -> list[tuple[datetime, datetime]]:
    result = []
    for row in rows:
        if row["scope"] != "genel":
            continue
        left, right = datetime.fromisoformat(row["start_local"]), datetime.fromisoformat(row["end_local"])
        if left >= right or not row["source"].strip():
            raise ValueError("Each general curfew needs start < end and an official source")
        if left.tzinfo or right.tzinfo or left.minute or right.minute or left.second or right.second:
            raise ValueError("Curfews must use whole hours in naive Istanbul local time")
        result.append((left, right))
    return result


def curfew_mask(hours, intervals: list[tuple[datetime, datetime]]) -> tuple[bool, ...]:
    return tuple(any(left <= hour < right for left, right in intervals) for hour in hours)


def build_calendar(start: date, end: date, curfews: list[dict]) -> list[dict]:
    years = range(start.year, end.year + 1)
    public = holidays.country_holidays("TR", years=years, categories=(PUBLIC, HALF_DAY), language="tr")
    half_days = holidays.country_holidays("TR", years=years, categories=HALF_DAY, language="tr")
    intervals = general_intervals(curfews)
    rows = []
    for day in days_between(start, end):
        name = public.get(day, "")
        if "tahmini" in name:
            raise ValueError(f"Holiday date not confirmed: {day} {name}")
        half_name = half_days.get(day, "")
        hours = [datetime.combine(day, time(h)) for h in range(24)]
        rows.append({"date": day.isoformat(), "is_public_holiday": int(day in public),
                     "holiday_name": name,
                     "is_arife": int("Ramazan" in half_name or "Kurban" in half_name),
                     "curfew_hours": sum(curfew_mask(hours, intervals))})
    return rows


def write_csv(path: Path, rows: list[dict], fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".part")
    with temporary.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    curfews = build_curfews()
    calendar = build_calendar(START, END, curfews)
    write_csv(args.data_dir / "interim" / "curfews.csv", curfews, CURFEW_FIELDS)
    write_csv(args.data_dir / "interim" / "calendar.csv", calendar, CALENDAR_FIELDS)
    print(f"Calendar: {len(calendar)} days, {sum(r['is_public_holiday'] for r in calendar)} holiday dates, "
          f"{sum(r['is_arife'] for r in calendar)} arife dates")
    print(f"General curfews: {len(curfews)} non-overlapping intervals, "
          f"{sum(r['curfew_hours'] for r in calendar)} restricted hours")


if __name__ == "__main__":
    main()
