"""Collect Turkish Super Lig fixtures from the TFF season pages."""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
import unicodedata
from datetime import date, datetime
from pathlib import Path
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
TFF = "https://www.tff.org"
USER_AGENT = "FoDS-student-project/1.0 (academic coursework; rate-limited)"

# Page IDs come from TFF's official season fixture pages.
SEASONS = {
    "2020-21": (1529, 42),
    "2021-22": (1576, 38),
    "2022-23": (1628, 38),
    "2023-24": (1648, 38),
    "2024-25": (1730, 38),
}
FIELDS = (
    "match_id",
    "season",
    "week",
    "kickoff_local",
    "home_team",
    "away_team",
    "stadium_id",
    "is_derby",
    "fans_allowed",
    "home_goals",
    "away_goals",
    "overlap_same_day",
)
MATCH_LINK = re.compile(r"macId=(\d+)", re.IGNORECASE)
DATETIME = re.compile(r"(\d{2}\.\d{2}\.\d{4})\s+(\d{1,2}:\d{2})")
PLAYED_ROW = re.compile(
    r"^(?P<date>\d{2}\.\d{2}\.\d{4})\s+(?P<time>\d{1,2}:\d{2})\s+"
    r"(?P<home>.+?)\s+(?P<home_goals>\d+)\s*-\s*(?P<away_goals>\d+)\s+(?P<away>.+)$"
)
UNPLAYED_ROW = re.compile(
    r"^(?P<date>\d{2}\.\d{2}\.\d{4})\s+(?P<time>\d{1,2}:\d{2})\s+"
    r"(?P<home>.+?)\s+-\s+(?P<away>.+)$"
)
TEAM_KEYS = {
    "FENERBAHCE": "FB",
    "BESIKTAS": "BJK",
    "GALATASARAY": "GS",
    "BASAKSEHIR": "IBFK",
    "KASIMPASA": "KAS",
}
DERBY_TEAMS = {"FENERBAHCE", "BESIKTAS", "GALATASARAY"}


def normalize_team(team: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", team.upper()).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", " ", ascii_name).strip()


def stadium_id(team: str) -> str:
    normalized = normalize_team(team)
    return next((code for key, code in TEAM_KEYS.items() if key in normalized), "")


def is_derby(home: str, away: str) -> int:
    teams = (normalize_team(home), normalize_team(away))
    return int(all(any(key in team for key in DERBY_TEAMS) for team in teams))


def parse_row_text(text: str) -> dict | None:
    text = re.sub(r"\bDetaylar\b", "", text, flags=re.IGNORECASE)
    text = " ".join(text.split())
    played = PLAYED_ROW.match(text)
    if played:
        row = played.groupdict()
        row["home_goals"] = int(row["home_goals"])
        row["away_goals"] = int(row["away_goals"])
        return row
    unplayed = UNPLAYED_ROW.match(text)
    if unplayed:
        row = unplayed.groupdict()
        row.update(home_goals="", away_goals="")
        return row
    return None


def parse_week_html(html: bytes) -> tuple[list[dict], int]:
    soup = BeautifulSoup(html, "html.parser")
    matches, seen, failures = [], set(), 0
    for link in soup.find_all("a", href=MATCH_LINK):
        match_id = MATCH_LINK.search(link["href"]).group(1)
        if match_id in seen:
            continue
        seen.add(match_id)
        node, row, has_match_text = link, None, False
        for _ in range(8):
            node = node.parent
            if node is None:
                break
            ids = {MATCH_LINK.search(a["href"]).group(1) for a in node.find_all("a", href=MATCH_LINK)}
            if len(ids) > 1:
                break
            text = " ".join(node.get_text(" ", strip=True).split())
            date_match = DATETIME.search(text)
            if date_match:
                has_match_text = True
                row = parse_row_text(text[date_match.start():])
                break
        if has_match_text and row is None:
            failures += 1
            continue
        if row is None:
            continue
        row["match_id"] = match_id
        matches.append(row)
    return matches, failures


def read_robots(session: requests.Session) -> tuple[RobotFileParser | None, float]:
    url = f"{TFF}/robots.txt"
    response = session.get(url, timeout=(10, 30))
    if response.status_code == 404:
        print("TFF robots.txt returned 404; continuing with the 2-second delay.", file=sys.stderr)
        return None, 0.0
    response.raise_for_status()
    parser = RobotFileParser(url)
    parser.parse(response.text.splitlines())
    return parser, parser.crawl_delay(USER_AGENT) or 0.0


def fetch_page(session: requests.Session, url: str) -> bytes:
    response = session.get(url, timeout=(10, 60))
    response.raise_for_status()
    return response.content


def build_match(raw: dict, season: str, week: int) -> dict:
    kickoff = datetime.strptime(f"{raw['date']} {raw['time']}", "%d.%m.%Y %H:%M")
    home, away = raw["home"].strip(), raw["away"].strip()
    return {
        "match_id": raw["match_id"],
        "season": season,
        "week": week,
        "kickoff_local": kickoff.strftime("%Y-%m-%d %H:%M:00"),
        "home_team": home,
        "away_team": away,
        "stadium_id": stadium_id(home),
        "is_derby": is_derby(home, away),
        # TFF allowed spectators for the 2021-22 season; 2020-21 matches were closed.
        "fans_allowed": int(season != "2020-21"),
        "home_goals": raw["home_goals"],
        "away_goals": raw["away_goals"],
    }


def mark_same_day_overlap(rows: list[dict]) -> set[str]:
    dates = {
        stadium: {row["kickoff_local"][:10] for row in rows if row["stadium_id"] == stadium}
        for stadium in ("BJK", "KAS")
    }
    overlap_dates = dates["BJK"] & dates["KAS"]
    for row in rows:
        row["overlap_same_day"] = int(
            row["stadium_id"] in ("BJK", "KAS") and row["kickoff_local"][:10] in overlap_dates
        )
    return overlap_dates


def collect(args: argparse.Namespace) -> list[dict]:
    start, end = date.fromisoformat(args.start_date), date.fromisoformat(args.end_date)
    if end < start:
        raise ValueError("--end-date must be on or after --start-date")
    seasons = [s.strip() for s in args.seasons.split(",") if s.strip()]
    unknown = sorted(set(seasons) - SEASONS.keys())
    if unknown:
        raise ValueError(f"Unknown season(s): {', '.join(unknown)}")

    cache = args.data_dir / "raw" / "tff"
    output = args.data_dir / "interim" / "matches.csv"
    cache.mkdir(parents=True, exist_ok=True)
    pages = [(s, week, cache / f"{s}_w{week:02d}.html")
             for s in seasons for week in range(1, SEASONS[s][1] + 1)]
    needs_network = args.refresh or any(not path.exists() for _, _, path in pages)

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    robots, crawl_delay = read_robots(session) if needs_network else (None, 0.0)
    delay = max(args.delay, crawl_delay)
    if needs_network:
        time.sleep(delay)
    rows_by_id = {}
    parse_failures = 0
    season_counts = {season: 0 for season in seasons}

    for index, (season, week, path) in enumerate(pages, start=1):
        if path.exists() and not args.refresh:
            html = path.read_bytes()
        else:
            url = f"{TFF}/Default.aspx?pageID={SEASONS[season][0]}&hafta={week}"
            if robots is not None and not robots.can_fetch(USER_AGENT, url):
                raise RuntimeError(f"TFF robots.txt does not allow this page: {url}")
            html = fetch_page(session, url)
            path.write_bytes(html)
            time.sleep(delay)

        parsed, failures = parse_week_html(html)
        if index == 1 or index % 10 == 0 or index == len(pages):
            print(f"{season} week {week}/{SEASONS[season][1]}: {len(parsed)} matches")
        parse_failures += failures
        for raw in parsed:
            try:
                row = build_match(raw, season, week)
            except ValueError:
                parse_failures += 1
                continue
            kickoff_date = date.fromisoformat(row["kickoff_local"][:10])
            if start <= kickoff_date <= end:
                rows_by_id[row["match_id"]] = row
                season_counts[season] += 1

    if not rows_by_id:
        raise RuntimeError(f"No matches parsed. Inspect cached HTML under {cache}")
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows_by_id.values(), key=lambda r: (r["kickoff_local"], r["match_id"]))
    overlap_dates = mark_same_day_overlap(rows)
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} matches to {output}")
    print(f"BJK/KAS same-day home matches: {len(overlap_dates)} dates, "
          f"{sum(row['overlap_same_day'] for row in rows)} matches")
    for season, count in season_counts.items():
        print(f"{season}: {count}")
    if parse_failures:
        print(f"Warning: {parse_failures} match rows could not be parsed; inspect the TFF cache.", file=sys.stderr)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seasons", default=",".join(SEASONS), help="Comma-separated TFF seasons")
    parser.add_argument("--start-date", default="2020-08-01", help="Inclusive ISO date")
    parser.add_argument("--end-date", default="2025-01-31", help="Inclusive ISO date")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--delay", type=float, default=2.0, help="Minimum delay between TFF requests")
    parser.add_argument("--refresh", action="store_true", help="Download pages again, replacing cache")
    args = parser.parse_args()
    if args.delay < 0:
        parser.error("--delay cannot be negative")
    try:
        collect(args)
    except (requests.RequestException, ValueError, RuntimeError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
