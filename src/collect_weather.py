"""Collect hourly Open-Meteo history for the five Istanbul stadiums."""

from __future__ import annotations

import argparse
import csv
import sys
import time
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
URL = "https://archive-api.open-meteo.com/v1/archive"
HOURLY = ("temperature_2m", "precipitation", "rain", "snowfall", "wind_speed_10m", "weather_code")
STADIUMS = {
    "FB": (40.98778, 29.03694),
    "BJK": (41.03917, 28.99417),   # 27.11.2026 düzeltildi (bkz. collect_ibb.py)
    "GS": (41.10278, 28.99056),
    "IBFK": (41.12278, 28.80861),
    "KAS": (41.03278, 28.97250),
}
FIELDS = ("datetime_local", "stadium_id", *HOURLY)


def get_hourly(session: requests.Session, stadium_id: str, lat: float, lon: float,
               start: str, end: str) -> list[dict]:
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start,
        "end_date": end,
        "hourly": ",".join(HOURLY),
        "timezone": "Europe/Istanbul",
    }
    for attempt in range(4):
        try:
            response = session.get(URL, params=params, timeout=(10, 120))
            if response.status_code == 429 or response.status_code >= 500:
                raise requests.HTTPError(f"HTTP {response.status_code}")
            response.raise_for_status()
            payload = response.json()
            if payload.get("error"):
                raise RuntimeError(payload.get("reason", "Open-Meteo returned an error"))
            if payload.get("timezone") != "Europe/Istanbul" or payload.get("utc_offset_seconds") != 10800:
                raise RuntimeError(f"{stadium_id}: Open-Meteo did not return Istanbul local time")
            hourly = payload.get("hourly", {})
            required = {"time", *HOURLY}
            missing = required - hourly.keys()
            if missing:
                raise RuntimeError(f"{stadium_id}: missing API fields: {', '.join(sorted(missing))}")
            lengths = {len(hourly[key]) for key in required}
            if len(lengths) != 1:
                raise RuntimeError(f"{stadium_id}: Open-Meteo returned unequal hourly arrays")
            return [
                {
                    "datetime_local": timestamp.replace("T", " ") + ":00",
                    "stadium_id": stadium_id,
                    **{key: hourly[key][i] for key in HOURLY},
                }
                for i, timestamp in enumerate(hourly["time"])
            ]
        except requests.RequestException as error:
            if attempt == 3:
                raise RuntimeError(f"Open-Meteo request failed for {stadium_id}: {error}") from error
            time.sleep(2 ** (attempt + 1))
    return []


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", default="2020-08-01", help="Inclusive ISO date")
    parser.add_argument("--end-date", default="2025-01-31", help="Inclusive ISO date")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between location requests")
    args = parser.parse_args()
    try:
        start, end = date.fromisoformat(args.start_date), date.fromisoformat(args.end_date)
    except ValueError as error:
        parser.error(str(error))
    if end < start:
        parser.error("--end-date must be on or after --start-date")
    if args.delay < 0:
        parser.error("--delay cannot be negative")

    session = requests.Session()
    session.headers.update({"User-Agent": "FoDS-student-project/1.0 (academic coursework)"})
    rows = []
    for index, (stadium_id, (lat, lon)) in enumerate(STADIUMS.items()):
        print(f"Fetching weather: {stadium_id}")
        rows.extend(get_hourly(session, stadium_id, lat, lon, args.start_date, args.end_date))
        if index < len(STADIUMS) - 1:
            time.sleep(args.delay)

    output = args.data_dir / "interim" / "weather_hourly.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {output}")


if __name__ == "__main__":
    try:
        main()
    except (requests.RequestException, RuntimeError) as error:
        sys.exit(f"Error: {error}")
