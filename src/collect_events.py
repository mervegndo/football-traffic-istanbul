"""Faz 2 etkinlik listesi: 5 stadyumda Süper Lig DIŞI maçlar ve şehir geneli etkinlikler.

Çalıştırma (proje kökünden):
    python src/collect_events.py             # depodaki Wikipedia anlık görüntüsünden events.csv üretir
    python src/collect_events.py --refresh   # Wikipedia API'den yeniden indirir (internet gerekir),
                                             # anlık görüntüyü günceller ve farkları yazar

Neden gerekli?
  Kontrol günleri "o stadyumda Süper Lig maçı olmayan" günlerden seçildi. Ama aynı stadyumda o gün
  Avrupa kupası, Türkiye Kupası, milli maç, hazırlık maçı veya başka bir takımın Süper Lig maçı
  (ör. Eyüpspor 2024-25'te Kasımpaşa'nın stadyumunda oynadı) olabilir. O gün trafik zaten yavaştır,
  baseline aşağı çekilir ve maç etkisi olduğundan KÜÇÜK görünür. model_h1.py bu günleri kontrol günü
  olarak kullanmaz.

Çıktı: data/interim/events.csv
  stadium_id   FB, BJK, GS, IBFK, KAS ya da CITY (şehir geneli)
  start_local  etkinliğin başlangıcı (saat bilinmiyorsa gün 00:00)
  end_local    bitiş (saat bilinmiyorsa ertesi gün 00:00)
  category     europe_or_cup | national | friendly | other_league | marathon
  description  ev sahibi - konuk, tur
  source       Wikipedia sayfası

Kaynak: İngilizce Wikipedia kulüp sezonu sayfaları (5 kulüp x 5 sezon), Türkiye Kupası sezon sayfaları,
"Turkey national football team results (2020–present)", aynı stadyumu kullanan diğer İstanbul
kulüplerinin sezon sayfaları ve "Istanbul Marathon". Sayfalardaki {{Football box}} şablonları okunur;
stadyum adı 5 stadyumdan biriyse ve o gün matches.csv'de o stadyumda Süper Lig maçı yoksa satır alınır.
Anlık görüntü 22.11.2026'da alındı: data/external/events_wikipedia_2020_2025.csv (depoda).
Bilinen eksikler: Kasımpaşa'nın 2021-22 ve 2024-25 sezon sayfası yok (kupa maçları Türkiye Kupası
sayfasından geldi); konserler ve diğer etkinlikler yok (raporda sınırlılık olarak yazılır).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "external" / "events_wikipedia_2020_2025.csv"
SNAPSHOT_FIELDS = ("stadium_id", "date", "time_raw", "home", "away", "round_raw", "wikipedia_page")
OUT_FIELDS = ("stadium_id", "start_local", "end_local", "category", "description", "source")
START, END = "2020-08-01", "2025-01-31"
WIKI = "https://en.wikipedia.org/wiki/"

STADIUM_NAMES = {   # Wikipedia'daki stadyum adı -> bizim kod
    "Şükrü Saracoğlu Stadium": "FB", "Ülker": "FB", "Ülker Stadium": "FB",
    "Nef Stadium": "GS", "Türk Telekom Stadium": "GS", "Türk Telekom": "GS", "Rams Park": "GS",
    "Vodafone Park": "BJK", "Beşiktaş Stadium": "BJK", "Tüpraş Stadyumu": "BJK", "Beşiktaş Park": "BJK",
    "Beşiktaş Park, Istanbul": "BJK",
    "Başakşehir Fatih Terim Stadium": "IBFK", "Başakşehir Fatih Terim": "IBFK", "Fatih Terim Stadium": "IBFK",
    "Recep Tayyip Erdoğan Stadium": "KAS", "Recep Tayyip Erdoğan": "KAS",
}
CLUBS = ("Fenerbahçe S.K.", "Galatasaray S.K.", "Beşiktaş J.K.", "İstanbul Başakşehir F.K.", "Kasımpaşa S.K.")
SEASONS = ("2020–21", "2021–22", "2022–23", "2023–24", "2024–25")
OTHER_PAGES = (
    "2024–25 Eyüpspor season", "2022–23 İstanbulspor season", "2023–24 İstanbulspor season",
    "2020–21 Fatih Karagümrük S.K. season", "2021–22 Fatih Karagümrük S.K. season",
    "2022–23 Fatih Karagümrük S.K. season", "2023–24 Fatih Karagümrük S.K. season",
    "2022–23 Ümraniyespor season", "2023–24 Pendikspor season",
    *(f"{s} Turkish Cup" for s in SEASONS),
    "Turkey national football team results (2020–present)",
    "2021 Turkish Super Cup", "2022 Turkish Super Cup", "2023 Turkish Super Cup", "2024 Turkish Super Cup",
)
OTHER_LEAGUE_CLUBS = ("Eyüpspor", "İstanbulspor", "Karagümrük", "Ümraniyespor", "Pendikspor")

# İstanbul Maratonu (Wikipedia "Istanbul Marathon": "... marathon was held on ..."). Köprü ve sahil yolu
# kapanması yaklaşık sabah 06:00 - öğleden sonra 15:00 (yaklaşık; saat kutusu düzeyinde kullanılır).
MARATHON_DATES = ("2020-11-08", "2021-11-07", "2022-11-06", "2023-11-05", "2024-11-03")
MARATHON_HOURS = (6, 15)
MARATHON_SOURCE = WIKI + "Istanbul_Marathon"


# --------------------------------------------------------------------------- Wikipedia ayrıştırma
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"], start=1)}


def clean(s: str) -> str:
    """Wiki işaretlerini temizler: [[Bağlantı|Metin]] -> Metin, {{şablon}} ve <ref> silinir."""
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s or "", flags=re.S)
    s = re.sub(r"\[\[([^\]|]*\|)?([^\]]*)\]\]", r"\2", s)
    s = re.sub(r"\{\{[^}]*\}\}", "", s)
    s = re.sub(r"<[^>]+>", "", s).replace("'''", "")
    return re.sub(r"\s+", " ", s).strip()


def football_boxes(wikitext: str) -> list[dict]:
    """{{Football box ...}} şablonlarını alanlarına ayırır (iç içe {{ }} süslü parantezleri sayarak)."""
    out = []
    for m in re.finditer(r"\{\{\s*[Ff]ootball ?box( collapsible)?\s*\n?\|", wikitext):
        i, depth, j = m.start(), 0, m.start()
        while j < len(wikitext):
            if wikitext.startswith("{{", j):
                depth += 1
                j += 2
                continue
            if wikitext.startswith("}}", j):
                depth -= 1
                j += 2
                if depth == 0:
                    break
                continue
            j += 1
        fields = {}
        for part in re.split(r"\n\s*\|", wikitext[i:j - 2]):   # j-2: kapanış }} son alana karışmasın
            k = part.find("=")
            if k > 0:
                fields[part[:k].strip()] = part[k + 1:].strip()
        out.append(fields)
    return out


def iso_date(text: str) -> str | None:
    m = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", text or "")
    if not m or m.group(2).lower() not in MONTHS:
        return None
    return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1))).isoformat()


def fetch_wikitext(title: str) -> str | None:
    q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "wikitext", "format": "json",
                                "formatversion": 2, "redirects": 1})
    req = urllib.request.Request("https://en.wikipedia.org/w/api.php?" + q,
                                 headers={"User-Agent": "football-traffic-course-project/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data.get("parse", {}).get("wikitext")


def rows_from_page(title: str, wikitext: str) -> list[dict]:
    rows = []
    for f in football_boxes(wikitext):
        sid = STADIUM_NAMES.get(clean(f.get("stadium", "")))
        d = iso_date(clean(f.get("date", "")))
        if not sid or not d or not (START <= d <= END):
            continue
        t = re.search(r"\d{1,2}[:.]\d{2}", clean(f.get("time", "")))
        tz = "(CET)" if re.search(r"CET|CEST", f.get("time", "")) else ""
        rows.append({"stadium_id": sid, "date": d, "time_raw": (t.group(0).replace(".", ":") + tz) if t else "",
                     "home": clean(f.get("team1", "")), "away": clean(f.get("team2", "")),
                     "round_raw": clean(f.get("round", "")), "wikipedia_page": title})
    return rows


def league_home_dates() -> set[tuple[str, str]]:
    import pandas as pd
    m = pd.read_csv(ROOT / "data" / "interim" / "matches.csv", parse_dates=["kickoff_local"])
    m = m[m.stadium_id.notna()]
    return set(zip(m.stadium_id, m.kickoff_local.dt.strftime("%Y-%m-%d")))


def refresh() -> list[dict]:
    league = league_home_dates()
    pages = [f"{s} {c} season" for c in CLUBS for s in SEASONS] + list(OTHER_PAGES)
    found, seen = [], set()
    for p in pages:
        text = fetch_wikitext(p)
        if text is None:
            print(f"  sayfa yok: {p}")
            continue
        for r in rows_from_page(p, text):
            key = (r["stadium_id"], r["date"])
            if key in league or key in seen:
                continue
            # Wikipedia ile TFF tarihi 1 gün farklı olan Süper Lig maçları (aynı maç) etkinlik sayılmaz
            d = date.fromisoformat(r["date"])
            if re.fullmatch(r"\d+", r["round_raw"]) and any(
                    (r["stadium_id"], (d + timedelta(days=k)).isoformat()) in league for k in (-1, 1)):
                continue
            seen.add(key)
            found.append(r)
    return sorted(found, key=lambda r: (r["date"], r["stadium_id"]))


# --------------------------------------------------------------------------- events.csv
def category(r: dict) -> str:
    if r["home"] == "Turkey" or "national" in r["wikipedia_page"]:
        return "national"
    if re.search(r"friendl|Pre-season|Tour", r["round_raw"], re.I):
        return "friendly"
    if any(c in r["home"] for c in OTHER_LEAGUE_CLUBS) or any(c in r["wikipedia_page"] for c in OTHER_LEAGUE_CLUBS):
        return "other_league"
    return "europe_or_cup"


def build_events(snapshot: list[dict]) -> list[dict]:
    out = []
    for r in snapshot:
        day = datetime.fromisoformat(r["date"])
        t = re.match(r"(\d{1,2}):(\d{2})", r["time_raw"])
        if t and "(CET)" not in r["time_raw"]:
            start = day.replace(hour=int(t.group(1)), minute=int(t.group(2)))
            s, e = start - timedelta(hours=3), start + timedelta(hours=4)   # maç penceresiyle aynı genişlik
        else:
            s, e = day, day + timedelta(days=1)                               # saat belirsiz: bütün gün
        out.append({"stadium_id": r["stadium_id"], "start_local": s.isoformat(sep=" "),
                    "end_local": e.isoformat(sep=" "), "category": category(r),
                    "description": f"{r['home']} - {r['away']} ({r['round_raw']})".strip(),
                    "source": WIKI + r["wikipedia_page"].replace(" ", "_")})
    for d in MARATHON_DATES:
        day = datetime.fromisoformat(d)
        out.append({"stadium_id": "CITY", "start_local": day.replace(hour=MARATHON_HOURS[0]).isoformat(sep=" "),
                    "end_local": day.replace(hour=MARATHON_HOURS[1]).isoformat(sep=" "), "category": "marathon",
                    "description": "İstanbul Maratonu (yol kapamaları, yaklaşık saatler)", "source": MARATHON_SOURCE})
    return sorted(out, key=lambda r: r["start_local"])


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], fields) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--refresh", action="store_true", help="Wikipedia API'den yeniden indir (internet gerekir)")
    args = ap.parse_args()
    if args.refresh:
        old = {(r["stadium_id"], r["date"]) for r in read_csv(SNAPSHOT)} if SNAPSHOT.exists() else set()
        new = refresh()
        keys = {(r["stadium_id"], r["date"]) for r in new}
        print(f"Wikipedia: {len(new)} etkinlik. Anlık görüntüde olup şimdi olmayan: {sorted(old - keys)}; "
              f"yeni: {sorted(keys - old)}")
        write_csv(SNAPSHOT, new, SNAPSHOT_FIELDS)
    snap = read_csv(SNAPSHOT)
    events = build_events(snap)
    write_csv(ROOT / "data" / "interim" / "events.csv", events, OUT_FIELDS)
    by = {}
    for e in events:
        by[(e["stadium_id"], e["category"])] = by.get((e["stadium_id"], e["category"]), 0) + 1
    print(f"events.csv: {len(events)} satır")
    for k in sorted(by):
        print(f"  {k[0]:5s} {k[1]:14s} {by[k]}")


if __name__ == "__main__":
    main()
