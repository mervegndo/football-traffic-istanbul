#!/usr/bin/env python3
"""
COM0411 - Proje 3: Futbol maçlarının İstanbul trafiğine etkisi
Otomatik veri toplama ve birleştirme hattı (tek dosya).

Komutlar:
  python data_pipeline.py ibb      # İBB aylık CSV'lerini indir, sadece stadyum hücrelerini süz, kapsama raporu çıkar
  python data_pipeline.py weather  # Open-Meteo'dan saatlik hava verisi
  python data_pipeline.py tff      # TFF haftalık fikstür sayfalarından maç tarihi/saati
  python data_pipeline.py merge    # Hepsini stadyum-saat paneline birleştir
  python data_pipeline.py report   # Aylık kapsama raporunu (eksik gün/saat) yazdır

Ayrıntı için README.md. Stadyum koordinatları YAKLAŞIKTIR; kullanmadan önce doğrulayın.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path
from urllib import robotparser

import numpy as np
import pandas as pd
import requests

UA = "COM0411-student-project/1.0 (academic coursework; polite, rate-limited)"

# ----------------------------------------------------------------------------
# Yapılandırma
# ----------------------------------------------------------------------------
# (enlem, boylam, [iç saha takımı anahtar kelimeleri - büyük harf, Türkçe karakter yok])
# KOORDİNATLAR YAKLAŞIK (hafızadan). Harita üzerinden doğrulayıp düzeltin.
STADIUMS = {
    "Kadikoy_Fenerbahce": (40.9877, 29.0369, ["FENERBAHCE"]),
    "Seyrantepe_Galatasaray": (41.1033, 28.9910, ["GALATASARAY"]),
    "Besiktas_Besiktas": (41.0391, 29.0073, ["BESIKTAS"]),
    "Basaksehir": (41.1100, 28.8090, ["BASAKSEHIR"]),
    "Kasimpasa": (41.0486, 28.9648, ["KASIMPASA"]),
}

# TFF sezon sayfaları (TFF'nin "Geçmiş Sezon Arşivleri" bağlantılarından; tarayıcıda doğrulayın)
TFF_SEASONS = {"2023-24": 1648, "2024-25": 1730, "2025-26": 1768}

# İBB "Saatlik Trafik Yoğunluk Veri Seti" kaynak kimlikleri (veri seti sayfasından alındı)
IBB_DATASET = "3ee6d744-5da2-40c8-9cd6-0e3e41f1928f"
IBB_RESOURCES = {
    "202308": "f6a1e2d7-0d9f-4d84-90c6-2729a0869308",
    "202309": "7b9a35a7-dc9c-4044-b117-1c0003104630",
    "202310": "342488a2-a00f-4ba7-bb4a-345f75f1120d",
    "202311": "e6a18077-2bd9-4201-8d4a-5398b0e2d99c",
    "202312": "aa58374d-ef6f-411f-8271-5b63eefe4fde",
    "202401": "7d9cbf11-f4b8-464d-bb3a-642b79e8b32b",
    "202402": "601cd734-9a62-44e0-89e5-bbfc2161d389",
    "202403": "b67e9415-0ba8-4319-8d36-359240a93808",
    "202404": "0c7d60f3-8349-4836-a1c2-56ec93cbbd50",
    "202405": "674604c8-8d08-42ff-a0b3-e2bde9f39455",
    "202406": "674ba2c5-76b0-4f24-8e17-9aa2071d2572",
    "202407": "0019216e-48e0-4cec-9ab8-93d67f66dac3",
    "202408": "168467fe-0495-4cdf-a93a-7c1e91179457",
    "202409": "914cb0b9-d941-4408-98eb-f378519c26f4",
    "202410": "d291989c-429d-4e61-9c70-1f76294b96b8",
    "202411": "bedd5ab2-9a00-4966-9921-9672d4478a51",
    "202412": "76671ebe-2fd2-426f-b85a-e3772263f483",
    "202501": "57cb067b-1a0b-460b-8342-7884bd4537e8",
}

WEATHER_VARS = ("temperature_2m,relative_humidity_2m,precipitation,rain,snowfall,"
                "wind_speed_10m,wind_gusts_10m,weather_code")

_TR = str.maketrans("İIıŞşĞğÜüÖöÇç", "IIISSGGUUOOCC")


def norm(s: str) -> str:
    return str(s).translate(_TR).upper()


# ----------------------------------------------------------------------------
# Yardımcılar
# ----------------------------------------------------------------------------
_B32 = "0123456789bcdefghjkmnpqrstuvwxyz"


def geohash_encode(lat, lon, precision=6):
    la, lo, bits, even = [-90.0, 90.0], [-180.0, 180.0], [], True
    while len(bits) < 5 * precision:
        rng, v = (lo, lon) if even else (la, lat)
        mid = (rng[0] + rng[1]) / 2
        if v >= mid:
            bits.append(1); rng[0] = mid
        else:
            bits.append(0); rng[1] = mid
        even = not even
    return "".join(_B32[int("".join(map(str, bits[i:i + 5])), 2)] for i in range(0, len(bits), 5))


def hav_km(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = (np.sin((lat2 - lat1) * p / 2) ** 2
         + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2)
    return 2 * 6371 * np.arcsin(np.sqrt(a))


def month_range(start: str, end: str):
    return [p.strftime("%Y%m") for p in pd.period_range(start, end, freq="M")]


def paths(args):
    root = Path(args.data_dir)
    raw, out = root / "raw", root / "processed"
    raw.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    return root, raw, out


def http_get(url, *, stream=False, params=None, tries=4, timeout=(10, 120)):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, stream=stream, timeout=timeout,
                             headers={"User-Agent": UA})
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            last = e
            wait = 2 ** (i + 1)
            print(f"  ! {url[:80]}... hata: {e} ({wait}s sonra tekrar)", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"İstek başarısız: {url}: {last}")


# ----------------------------------------------------------------------------
# 1) İBB trafik verisi
# ----------------------------------------------------------------------------
def download_ibb(ym, raw_dir):
    dest = raw_dir / f"traffic_density_{ym}.csv"
    if dest.exists():
        return dest
    url = (f"https://data.ibb.gov.tr/dataset/{IBB_DATASET}/resource/{IBB_RESOURCES[ym]}"
           f"/download/traffic_density_{ym}.csv")
    print(f"  indiriliyor: {url}")
    tmp = dest.with_suffix(".part")
    with http_get(url, stream=True) as r, open(tmp, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk)
    tmp.rename(dest)
    return dest


def process_month(path, ym, radius_km, out_dir):
    """Aylık CSV'yi parça parça oku; stadyum hücrelerini süz; şehir geneli saatlik özet ve kapsama raporu üret."""
    y, m = int(ym[:4]), int(ym[4:])
    start = pd.Timestamp(y, m, 1)
    expected = pd.date_range(start, start + pd.offsets.MonthEnd(0) + pd.Timedelta(hours=23), freq="h")

    seen, maps, kept, agg, all_cells, n_rows = set(), [], [], [], set(), 0
    cmap = pd.DataFrame(columns=["GEOHASH", "stadium", "dist_km"])
    reader = pd.read_csv(path, encoding="utf-8-sig", dtype={"GEOHASH": str},
                         parse_dates=["DATE_TIME"], chunksize=500_000)
    for ch in reader:
        n_rows += len(ch)
        all_cells.update(ch.GEOHASH.unique())
        agg.append(ch.groupby("DATE_TIME").agg(n_cells=("GEOHASH", "size"),
                                               vehicles=("NUMBER_OF_VEHICLES", "sum"),
                                               speed_sum=("AVERAGE_SPEED", "sum")))
        new = ch.loc[~ch.GEOHASH.isin(seen), ["GEOHASH", "LATITUDE", "LONGITUDE"]].drop_duplicates("GEOHASH")
        if len(new):
            seen.update(new.GEOHASH)
            for name, (la, lo, _) in STADIUMS.items():
                d = hav_km(la, lo, new.LATITUDE.values, new.LONGITUDE.values)
                sel = d <= radius_km
                if sel.any():
                    maps.append(pd.DataFrame({"GEOHASH": new.GEOHASH.values[sel], "stadium": name,
                                              "dist_km": d[sel]}))
            if maps:
                cmap = pd.concat(maps, ignore_index=True)
        if len(cmap):
            kept.append(ch.merge(cmap, on="GEOHASH"))

    hourly = pd.concat(agg).groupby(level=0).sum()
    hourly["avg_speed"] = hourly.speed_sum / hourly.n_cells
    hourly.drop(columns="speed_sum").to_csv(out_dir / f"citywide_hourly_{ym}.csv")

    st = pd.concat(kept, ignore_index=True) if kept else pd.DataFrame()
    st.to_csv(out_dir / f"traffic_stadium_{ym}.csv.gz", index=False)

    missing = expected.difference(hourly.index)
    md = pd.Series(1, index=missing).groupby(missing.date).sum() if len(missing) else pd.Series(dtype=int)
    rec = {
        "ym": ym, "rows": n_rows, "cells_total": len(all_cells),
        "hours_present": int(len(expected) - len(missing)), "hours_expected": len(expected),
        "hours_missing": int(len(missing)),
        "missing_full_days": ";".join(str(d) for d, c in md.items() if c == 24),
        "missing_partial_days": ";".join(f"{d}({c}h)" for d, c in md.items() if c < 24),
    }
    for name, (la, lo, _) in STADIUMS.items():
        own = geohash_encode(la, lo)
        if len(st) and (st.stadium == name).any():
            s = st[st.stadium == name].groupby("GEOHASH").DATE_TIME.nunique()
            rec[f"{name}__cells"] = int(len(s))
            rec[f"{name}__min_hours_any_cell"] = int(s.min())
        else:
            rec[f"{name}__cells"], rec[f"{name}__min_hours_any_cell"] = 0, 0
        rec[f"{name}__own_cell_present"] = own in all_cells
    (out_dir / f"coverage_{ym}.json").write_text(json.dumps(rec, ensure_ascii=False))
    return rec


def cmd_ibb(args):
    _, raw, out = paths(args)
    for ym in month_range(args.start, args.end):
        if ym not in IBB_RESOURCES and not args.from_dir:
            print(f"{ym}: kaynak kimliği tabloda yok, atlandı (IBB_RESOURCES'a ekleyin)")
            continue
        if (out / f"coverage_{ym}.json").exists() and not args.force:
            print(f"{ym}: zaten işlenmiş (yeniden için --force)")
            continue
        print(f"{ym}: işleniyor")
        if args.from_dir:
            p = Path(args.from_dir) / f"traffic_density_{ym}.csv"
            if not p.exists():
                print(f"  ! {p} yok, atlandı")
                continue
        else:
            p = download_ibb(ym, raw)
        rec = process_month(p, ym, args.radius, out)
        print(f"  saat {rec['hours_present']}/{rec['hours_expected']}  "
              f"eksik tam gün: {rec['missing_full_days'] or '-'}")
        if not args.from_dir and not args.keep_raw:
            p.unlink(missing_ok=True)
    cmd_report(args)


def cmd_report(args):
    _, _, out = paths(args)
    recs = [json.loads(p.read_text()) for p in sorted(out.glob("coverage_*.json"))]
    if not recs:
        print("Henüz kapsama raporu yok.")
        return
    df = pd.DataFrame(recs)
    df.to_csv(out / "coverage_report.csv", index=False)
    cols = ["ym", "hours_present", "hours_expected", "missing_full_days", "missing_partial_days"]
    print("\n=== Aylık kapsama ===")
    print(df[cols].to_string(index=False))
    own = [c for c in df.columns if c.endswith("__own_cell_present")]
    print("\n=== Stadyumun kendi hücresi veride var mı ===")
    print(df[["ym"] + own].to_string(index=False))
    print(f"\nYazıldı: {out / 'coverage_report.csv'}")


# ----------------------------------------------------------------------------
# 2) Hava durumu (Open-Meteo)
# ----------------------------------------------------------------------------
def weather_json_to_df(j, stadium):
    df = pd.DataFrame(j["hourly"])
    df["time"] = pd.to_datetime(df["time"])
    df.insert(0, "stadium", stadium)
    return df


def cmd_weather(args):
    _, _, out = paths(args)
    frames = []
    for name, (la, lo, _) in STADIUMS.items():
        print(f"hava: {name}")
        r = http_get("https://archive-api.open-meteo.com/v1/archive", params={
            "latitude": la, "longitude": lo, "start_date": args.start, "end_date": args.end,
            "hourly": WEATHER_VARS, "timezone": "Europe/Istanbul"})
        frames.append(weather_json_to_df(r.json(), name))
        time.sleep(1.0)
    w = pd.concat(frames, ignore_index=True)
    w.to_csv(out / "weather_hourly.csv", index=False)
    print(f"Yazıldı: {out / 'weather_hourly.csv'} ({len(w)} satır). "
          "Atıf: Open-Meteo.com (Zippenfenig, 2023) ve Copernicus/ERA5.")


# ----------------------------------------------------------------------------
# 3) TFF fikstürü
# ----------------------------------------------------------------------------
DT_RE = re.compile(r"(\d{2}\.\d{2}\.\d{4})\s+(\d{1,2}:\d{2})")
ROW_PLAYED = re.compile(r"^(?P<d>\d{2}\.\d{2}\.\d{4})\s+(?P<t>\d{1,2}:\d{2})\s+(?P<home>.+?)\s+"
                        r"(?P<hg>\d+)\s*-\s*(?P<ag>\d+)\s+(?P<away>.+)$")
ROW_UNPLAYED = re.compile(r"^(?P<d>\d{2}\.\d{2}\.\d{4})\s+(?P<t>\d{1,2}:\d{2})\s+(?P<home>.+?)\s+-\s+(?P<away>.+)$")
MAC_RE = re.compile(r"macId=(\d+)", re.I)


def parse_row_text(txt):
    txt = re.sub(r"\bDetaylar\b", "", txt).strip()
    txt = " ".join(txt.split())
    m = ROW_PLAYED.match(txt)
    if m:
        d = m.groupdict()
        return dict(date=d["d"], time=d["t"], home=d["home"].strip(), away=d["away"].strip(),
                    home_goals=int(d["hg"]), away_goals=int(d["ag"]))
    m = ROW_UNPLAYED.match(txt)
    if m:
        d = m.groupdict()
        return dict(date=d["d"], time=d["t"], home=d["home"].strip(), away=d["away"].strip(),
                    home_goals=None, away_goals=None)
    return None


def parse_week_html(html):
    """Haftalık sayfadan (macId bağlantısı + tarih/saat içeren) maç satırlarını çıkarır."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    out, seen, failed = [], set(), 0
    for a in soup.find_all("a", href=MAC_RE):
        mid = MAC_RE.search(a["href"]).group(1)
        if mid in seen:
            continue
        node, row = a, None
        for _ in range(8):
            node = node.parent
            if node is None:
                break
            ids = {MAC_RE.search(x["href"]).group(1) for x in node.find_all("a", href=MAC_RE)}
            if len(ids) > 1:
                break  # çok yukarı çıktık; bu bağlantının tarihli satırı yok
            txt = " ".join(node.get_text(" ", strip=True).split())
            if DT_RE.search(txt):
                txt = txt[DT_RE.search(txt).start():]
                row = parse_row_text(txt)
                if row is None:
                    failed += 1
                break
        if row:
            row["mac_id"] = int(mid)
            out.append(row)
            seen.add(mid)
    return out, failed


def cmd_tff(args):
    root, raw, out = paths(args)
    cache = raw / "tff"
    cache.mkdir(exist_ok=True)
    rp = robotparser.RobotFileParser()
    rp.set_url("https://www.tff.org/robots.txt")
    try:
        rp.read()
    except Exception as e:  # noqa: BLE001
        print(f"UYARI: robots.txt okunamadı ({e}). Kullanım koşullarını elle kontrol edin.")
        rp = None
    rows = []
    for season in args.seasons.split(","):
        pid = TFF_SEASONS[season]
        empty_streak = 0
        for week in range(1, args.max_week + 1):
            url = f"https://www.tff.org/Default.aspx?pageID={pid}&hafta={week}"
            if rp is not None and not rp.can_fetch(UA, url):
                sys.exit(f"robots.txt bu adresi yasaklıyor: {url}. Durduruldu.")
            f = cache / f"{season}_w{week:02d}.html"
            if f.exists():
                html = f.read_text(encoding="utf-8")
            else:
                html = http_get(url).text
                f.write_text(html, encoding="utf-8")
                time.sleep(args.delay)
            matches, failed = parse_week_html(html)
            print(f"{season} hafta {week:2d}: {len(matches)} maç" + (f"  (ayrıştırılamayan satır: {failed})" if failed else ""))
            for m in matches:
                m.update(season=season, week=week)
            rows += matches
            empty_streak = empty_streak + 1 if not matches else 0
            if empty_streak >= 2:
                print("  art arda 2 boş hafta, sezon bitti sayıldı (ya da ayrıştırıcı HTML'e uymuyor: "
                      f"{cache} içindeki dosyayı inceleyin)")
                break
    df = pd.DataFrame(rows)
    if df.empty:
        sys.exit("Hiç maç ayrıştırılamadı. data/raw/tff/*.html dosyasını açıp parse_week_html'i uyarlayın.")
    df = df.drop_duplicates("mac_id")
    df = df[["season", "week", "mac_id", "date", "time", "home", "away", "home_goals", "away_goals"]]
    df.to_csv(out / "fixtures.csv", index=False)
    print(f"\nYazıldı: {out / 'fixtures.csv'} ({len(df)} maç)")
    print(df.groupby("season").size().to_string())


# ----------------------------------------------------------------------------
# 4) Birleştirme: stadyum-saat paneli
# ----------------------------------------------------------------------------
def home_to_stadium(team):
    t = norm(team)
    for name, (_, _, kws) in STADIUMS.items():
        if any(k in t for k in kws):
            return name
    return None


def build_panel(tr, weather, fixtures, window=6, tz_shift=0):
    tr = tr.copy()
    tr["DATE_TIME"] = pd.to_datetime(tr["DATE_TIME"]) + pd.Timedelta(hours=tz_shift)
    pan = tr.groupby(["stadium", "DATE_TIME"]).agg(
        n_cells=("GEOHASH", "nunique"), avg_speed=("AVERAGE_SPEED", "mean"),
        min_speed=("MINIMUM_SPEED", "mean"), vehicles=("NUMBER_OF_VEHICLES", "sum")).reset_index()

    if weather is not None:
        w = weather.rename(columns={"time": "DATE_TIME"})
        pan = pan.merge(w, on=["stadium", "DATE_TIME"], how="left")

    fx = fixtures.copy()
    fx["stadium"] = fx["home"].map(home_to_stadium)
    fx["kickoff"] = pd.to_datetime(fx["date"] + " " + fx["time"], format="%d.%m.%Y %H:%M")
    fx = fx.dropna(subset=["stadium"])

    ev = []
    for r in fx.itertuples():
        k = r.kickoff.floor("h")
        for h in range(-window, window + 1):
            ev.append((r.stadium, k + pd.Timedelta(hours=h), r.mac_id, h, r.away, r.kickoff))
    ev = pd.DataFrame(ev, columns=["stadium", "DATE_TIME", "mac_id", "hours_to_kickoff", "opponent", "kickoff"])
    if len(ev):
        ev = (ev.assign(a=ev.hours_to_kickoff.abs()).sort_values("a")
                .drop_duplicates(["stadium", "DATE_TIME"]).drop(columns="a"))
    pan = pan.merge(ev, on=["stadium", "DATE_TIME"], how="left")

    match_days = set(zip(fx.stadium, fx.kickoff.dt.date))
    pan["date"] = pan.DATE_TIME.dt.date
    pan["hour"] = pan.DATE_TIME.dt.hour
    pan["dow"] = pan.DATE_TIME.dt.dayofweek
    pan["is_weekend"] = pan.dow >= 5
    pan["is_match_day"] = [(s, d) in match_days for s, d in zip(pan.stadium, pan.date)]

    # Her maç için pencerede kaç saat trafik verisi var?
    have = set(zip(pan.stadium, pan.DATE_TIME))
    cov = []
    for r in fx.itertuples():
        k = r.kickoff.floor("h")
        hrs = [k + pd.Timedelta(hours=h) for h in range(-window, window + 1)]
        n = sum((r.stadium, t) in have for t in hrs)
        cov.append(dict(mac_id=r.mac_id, season=r.season, stadium=r.stadium, home=r.home, away=r.away,
                        kickoff=r.kickoff, hours_with_traffic=n, hours_in_window=len(hrs),
                        coverage=round(n / len(hrs), 2)))
    return pan, pd.DataFrame(cov)


def cmd_merge(args):
    _, _, out = paths(args)
    files = sorted(out.glob("traffic_stadium_*.csv.gz"))
    if not files:
        sys.exit("Önce 'ibb' komutunu çalıştırın.")
    tr = pd.concat([pd.read_csv(f, dtype={"GEOHASH": str}) for f in files if f.stat().st_size > 30],
                   ignore_index=True)
    wf = out / "weather_hourly.csv"
    weather = pd.read_csv(wf, parse_dates=["time"]) if wf.exists() else None
    if weather is None:
        print("UYARI: weather_hourly.csv yok, hava sütunları eklenmeyecek.")
    ff = out / "fixtures.csv"
    if not ff.exists():
        sys.exit("Önce 'tff' komutunu çalıştırın.")
    fixtures = pd.read_csv(ff)
    pan, cov = build_panel(tr, weather, fixtures, window=args.window, tz_shift=args.tz_shift)
    pan.to_csv(out / "panel.csv.gz", index=False)
    cov.to_csv(out / "match_coverage.csv", index=False)
    print(f"panel.csv.gz: {len(pan)} satır | eşleşen maç sayısı: {len(cov)}")
    low = cov[cov.coverage < 0.8]
    print(f"Trafik kapsaması < %80 olan maç: {len(low)} / {len(cov)} (match_coverage.csv'ye bakın)")
    if weather is not None:
        print(f"Hava verisi olan satır oranı: {pan['temperature_2m'].notna().mean():.1%}")


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", default="data")
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("ibb"); p.set_defaults(fn=cmd_ibb)
    p.add_argument("--start", default="2023-08"); p.add_argument("--end", default="2025-01")
    p.add_argument("--radius", type=float, default=1.5, help="stadyum merkezine km (hücre merkezi)")
    p.add_argument("--from-dir", help="daha önce indirilmiş aylık CSV klasörü (indirme yapmaz)")
    p.add_argument("--keep-raw", action="store_true"); p.add_argument("--force", action="store_true")

    p = sp.add_parser("weather"); p.set_defaults(fn=cmd_weather)
    p.add_argument("--start", default="2023-08-01"); p.add_argument("--end", default="2025-01-31")

    p = sp.add_parser("tff"); p.set_defaults(fn=cmd_tff)
    p.add_argument("--seasons", default="2023-24,2024-25")
    p.add_argument("--max-week", type=int, default=38); p.add_argument("--delay", type=float, default=2.0)

    p = sp.add_parser("merge"); p.set_defaults(fn=cmd_merge)
    p.add_argument("--window", type=int, default=6, help="kickoff'tan ± saat")
    p.add_argument("--tz-shift", type=float, default=0.0,
                   help="İBB zaman damgasına eklenecek saat (saat dilimi testi için)")

    p = sp.add_parser("report"); p.set_defaults(fn=cmd_report)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
