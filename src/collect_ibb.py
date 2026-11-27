#!/usr/bin/env python3
"""
collect_ibb.py - İBB "Saatlik Trafik Yoğunluk Veri Seti"ni toplar ve stadyum çevresine süzer.

Sorumlu: Merve. Ortak kurallar için PROJE_REHBERI.md (bölüm 4 ve 5).
Eski legacy/data_pipeline.py'deki indirme ve parça parça okuma mantığı korunup şu noktalarda geliştirildi:
  * Ay listesi elle yazılmıyor, portalın CKAN API'sinden otomatik alınıyor (yeni ay eklenirse görülür).
  * Hücreler "1,5 km yarıçap" yerine rehberdeki HALKA tanımıyla seçiliyor (src/geo_utils.ring_cells).
  * Çıktılar rehberdeki şemaya göre (snake_case, parquet).
  * Ham dosya silinmeden önce sıkıştırılmış yedeği alınıp doğrulanıyor (SHA-256).

Komutlar (proje kök klasöründen, .venv aktifken):
  python src/collect_ibb.py list
      Portaldaki tüm aylık dosyaları listeler. İndirme yapmaz.
  python src/collect_ibb.py run --from-dir data/raw/ibb --months 202310,202501
      Daha önce indirilmiş dosyaları işler (test için).
  python src/collect_ibb.py run --start 2020-01 --end 2025-01 --backup
      İndirir, süzer, ham dosyanın .gz yedeğini alıp doğrular, sonra açık CSV'yi siler.
      (--keep-raw ile silinmez.) Yarıda kalırsa aynı komut kaldığı yerden devam eder: işlenmiş aylar atlanır.
      --force ile yeniden işlenir; o zaman indirme yapılmaz, doğrulanmış .gz yedeğinden okunur.
  python src/collect_ibb.py combine
      Aylık çıktıları tek tablolarda birleştirir ve kapsam raporunu yazar.
  python src/collect_ibb.py tzcheck --event "2023-10-21 20:00 FB"
      Saat dilimi kontrolü: bilinen bir maç akşamında stadyum çevresindeki hızı saat saat gösterir.

Çıktılar (data/interim/):
  ibb/traffic_cells_YYYYMM.parquet   hücre x saat (sadece stadyum halkaları)
  ibb/citywide_YYYYMM.parquet        şehir geneli saatlik özet
  ibb/coverage_YYYYMM.json           o ayın kapsam raporu
  traffic_cells.parquet, citywide_hourly.parquet, ibb_coverage.csv   (combine sonrası)
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import shutil
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_utils import encode, ring_cells  # noqa: E402

# ---------------------------------------------------------------------------
# Yapılandırma (PROJE_REHBERI.md bölüm 3 ile aynı olmalı)
# ---------------------------------------------------------------------------
STADIUMS = {  # stadium_id: (lat, lon). Wikipedia/Wikidata, OpenStreetMap ile kontrol edildi (27.11.2026)
    "FB": (40.98778, 29.03694),
    # 27.11.2026 düzeltme: eski değer (41.0391, 29.0073) stadyumun ~1,1 km doğusuna, Dolmabahçe Sarayı ile
    # Beşiktaş iskelesi arasına (içinde yol olmayan sxk9kn hücresine) düşüyordu. Doğru konum Wikidata Q14914703
    # (Beşiktaş Stadium). OpenStreetMap'teki stadyum alanının ağırlık merkezi (41.03942, 28.99449) de aynı yerde.
    # Stadyum alanı sxk97y ile sxk97z hücrelerinin sınırına oturuyor; merkez sxk97y'de, ikisi de halka 0-1'de.
    "BJK": (41.03917, 28.99417),
    "GS": (41.10278, 28.99056),
    "IBFK": (41.12278, 28.80861),
    "KAS": (41.03278, 28.97250),
}
MAX_RING = 2

CKAN_API = "https://data.ibb.gov.tr/api/3/action/package_show"
IBB_DATASET_ID = "3ee6d744-5da2-40c8-9cd6-0e3e41f1928f"  # legacy script'ten
UA = "football-traffic-istanbul/1.0 (university course project; polite, rate-limited)"

RAW_COLS = ["DATE_TIME", "GEOHASH", "MINIMUM_SPEED", "MAXIMUM_SPEED", "AVERAGE_SPEED", "NUMBER_OF_VEHICLES"]
RENAME = {"DATE_TIME": "datetime_local", "GEOHASH": "geohash", "MINIMUM_SPEED": "min_speed",
          "MAXIMUM_SPEED": "max_speed", "AVERAGE_SPEED": "avg_speed", "NUMBER_OF_VEHICLES": "n_vehicles"}
YM_RE = re.compile(r"(20[12]\d)(0[1-9]|1[0-2])")

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "ibb"
BACKUP_DIR = ROOT / "data" / "raw" / "ibb_backup"
OUT_DIR = ROOT / "data" / "interim" / "ibb"
INTERIM = ROOT / "data" / "interim"


# ---------------------------------------------------------------------------
# Hücre haritası: hangi geohash hangi stadyumun kaçıncı halkası?
# ---------------------------------------------------------------------------
def build_cell_map(max_ring: int = MAX_RING) -> pd.DataFrame:
    """Her stadyum için kendi hücresi + max_ring halka. Bir hücre iki stadyuma da düşebilir (iki satır)."""
    rows = []
    for sid, (lat, lon) in STADIUMS.items():
        own = encode(lat, lon, 6)
        for gh, ring in ring_cells(own, max_ring).items():
            rows.append({"geohash": gh, "stadium_id": sid, "ring": ring})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Portal: ay listesi ve indirme
# ---------------------------------------------------------------------------
def http_get(url, *, params=None, stream=False, tries=4, timeout=(15, 300)):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, stream=stream, timeout=timeout, headers={"User-Agent": UA})
            if r.status_code == 429 or r.status_code >= 500:
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            last = e
            wait = 2 ** (i + 1)
            print(f"  ! hata: {e} -> {wait} sn sonra tekrar", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"İstek başarısız: {url}: {last}")


# API çalışmazsa yedek plan: legacy script'teki elle toplanmış kaynak kimlikleri (2023-08 -> 2025-01)
LEGACY_RESOURCES = {
    "202308": "f6a1e2d7-0d9f-4d84-90c6-2729a0869308", "202309": "7b9a35a7-dc9c-4044-b117-1c0003104630",
    "202310": "342488a2-a00f-4ba7-bb4a-345f75f1120d", "202311": "e6a18077-2bd9-4201-8d4a-5398b0e2d99c",
    "202312": "aa58374d-ef6f-411f-8271-5b63eefe4fde", "202401": "7d9cbf11-f4b8-464d-bb3a-642b79e8b32b",
    "202402": "601cd734-9a62-44e0-89e5-bbfc2161d389", "202403": "b67e9415-0ba8-4319-8d36-359240a93808",
    "202404": "0c7d60f3-8349-4836-a1c2-56ec93cbbd50", "202405": "674604c8-8d08-42ff-a0b3-e2bde9f39455",
    "202406": "674ba2c5-76b0-4f24-8e17-9aa2071d2572", "202407": "0019216e-48e0-4cec-9ab8-93d67f66dac3",
    "202408": "168467fe-0495-4cdf-a93a-7c1e91179457", "202409": "914cb0b9-d941-4408-98eb-f378519c26f4",
    "202410": "d291989c-429d-4e61-9c70-1f76294b96b8", "202411": "bedd5ab2-9a00-4966-9921-9672d4478a51",
    "202412": "76671ebe-2fd2-426f-b85a-e3772263f483", "202501": "57cb067b-1a0b-460b-8342-7884bd4537e8",
}


def list_months() -> dict[str, str]:
    """CKAN API'den {YYYYMM: indirme_url} sözlüğü döndürür. API çalışmazsa legacy listeye düşer."""
    try:
        r = http_get(CKAN_API, params={"id": IBB_DATASET_ID})
        res = r.json()["result"]["resources"]
    except Exception as e:  # noqa: BLE001
        print(f"  ! CKAN API okunamadı ({e}). Yedek liste kullanılıyor: sadece 2023-08 -> 2025-01.", file=sys.stderr)
        return {ym: (f"https://data.ibb.gov.tr/dataset/{IBB_DATASET_ID}/resource/{rid}"
                     f"/download/traffic_density_{ym}.csv") for ym, rid in LEGACY_RESOURCES.items()}
    out = {}
    for x in res:
        url = x.get("url", "")
        m = YM_RE.search(url) or YM_RE.search(x.get("name", ""))
        if m and url.lower().endswith(".csv"):
            out[m.group(1) + m.group(2)] = url
    return dict(sorted(out.items()))


def download(url: str, dest: Path, tries: int = 5) -> Path:
    """Dosyayı .part olarak indirir, tamamı gelince asıl adına çevirir.
    Bağlantı indirmenin ORTASINDA koparsa (IncompleteRead) baştan tekrar dener: 5, 10, 20, 40 sn bekleyerek."""
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    print(f"  indiriliyor: {url}")
    last = None
    for i in range(tries):
        try:
            with http_get(url, stream=True) as r, open(tmp, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
                size = r.headers.get("Content-Length")
                if size and not r.headers.get("Content-Encoding"):
                    f.flush()
                    if tmp.stat().st_size != int(size):
                        raise OSError(f"eksik indi: {tmp.stat().st_size} / {size} bayt")
            tmp.replace(dest)
            return dest
        except (requests.RequestException, OSError) as e:
            last = e
            if i < tries - 1:
                wait = 5 * 2 ** i
                print(f"  ! indirme yarıda kesildi ({str(e)[:80]}), {wait} sn sonra baştan deneniyor", file=sys.stderr)
                time.sleep(wait)
    raise RuntimeError(f"{tries} denemede indirilemedi: {last}")


def backup_and_verify(src: Path) -> dict:
    """Ham CSV'yi .gz olarak yedekler, açıp SHA-256 ile birebir aynı olduğunu doğrular."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dst = BACKUP_DIR / (src.name + ".gz")
    h_src = hashlib.sha256()
    with open(src, "rb") as fi, gzip.open(dst, "wb", compresslevel=6) as fo:
        for chunk in iter(lambda: fi.read(1 << 20), b""):
            h_src.update(chunk)
            fo.write(chunk)
    h_chk = hashlib.sha256()
    with gzip.open(dst, "rb") as fi:
        for chunk in iter(lambda: fi.read(1 << 20), b""):
            h_chk.update(chunk)
    ok = h_src.hexdigest() == h_chk.hexdigest()
    rec = {"file": src.name, "backup": dst.name, "sha256": h_src.hexdigest(), "verified": ok,
           "raw_mb": round(src.stat().st_size / 1e6, 1), "gz_mb": round(dst.stat().st_size / 1e6, 1)}
    with open(BACKUP_DIR / "manifest.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


# ---------------------------------------------------------------------------
# Bir ayı işle
# ---------------------------------------------------------------------------
def process_month(path: Path, ym: str, cmap: pd.DataFrame) -> dict:
    """Aylık CSV'yi 500 bin satırlık parçalar hâlinde okur (bellek dolmasın diye)."""
    y, m = int(ym[:4]), int(ym[4:])
    start = pd.Timestamp(y, m, 1)
    expected = pd.date_range(start, start + pd.offsets.MonthEnd(0) + pd.Timedelta(hours=23), freq="h")
    wanted = set(cmap.geohash)

    # Eski yıllarda sütun adı/ayraç farklı olabilir: önce başlık satırına bakıp eşliyoruz.
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig") as f:
        header = f.readline()
    sep = ";" if header.count(";") > header.count(",") else ","
    cols = [c.strip().strip('"') for c in header.strip().split(sep)]
    colmap = {c: c.upper() for c in cols if c.upper() in RAW_COLS}
    lacking = [c for c in RAW_COLS if c not in colmap.values()]
    if lacking:
        raise ValueError(f"{path.name}: beklenen sütunlar yok: {lacking}. Dosyadaki sütunlar: {cols}")
    gh_col = next(c for c, u in colmap.items() if u == "GEOHASH")

    kept, city, all_cells, n_rows, n_dup = [], [], set(), 0, 0
    # "with": dosya iş bitince kesin kapanır (Windows açık dosyayı silmeye izin vermez)
    with pd.read_csv(path, encoding="utf-8-sig", sep=sep, usecols=list(colmap), dtype={gh_col: str},
                     chunksize=500_000) as reader:
        for ch in reader:
            ch = ch.rename(columns=colmap)
            n_rows += len(ch)
            ch["DATE_TIME"] = pd.to_datetime(ch["DATE_TIME"], format="mixed")
            all_cells.update(ch.GEOHASH.unique())
            city.append(ch.groupby("DATE_TIME").agg(n_cells=("GEOHASH", "size"),
                                                    speed_sum=("AVERAGE_SPEED", "sum"),
                                                    vehicles_city=("NUMBER_OF_VEHICLES", "sum")))
            sub = ch[ch.GEOHASH.isin(wanted)]
            if len(sub):
                kept.append(sub)

    # Şehir geneli saatlik özet
    cw = pd.concat(city).groupby(level=0).sum()
    cw["avg_speed_city"] = cw.speed_sum / cw.n_cells
    cw = cw.drop(columns="speed_sum").reset_index().rename(columns={"DATE_TIME": "datetime_local"})

    # Stadyum hücreleri
    st = pd.concat(kept, ignore_index=True) if kept else pd.DataFrame(columns=RAW_COLS)
    st = st.rename(columns=RENAME)
    n_dup = int(st.duplicated(["datetime_local", "geohash"]).sum())
    st = st.drop_duplicates(["datetime_local", "geohash"])
    st = st.merge(cmap, on="geohash", how="inner")
    st = st[["datetime_local", "geohash", "stadium_id", "ring", "min_speed", "max_speed", "avg_speed", "n_vehicles"]]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    st.to_parquet(OUT_DIR / f"traffic_cells_{ym}.parquet", index=False)
    cw.to_parquet(OUT_DIR / f"citywide_{ym}.parquet", index=False)

    # Kapsam raporu
    present = pd.DatetimeIndex(cw.datetime_local)
    missing = expected.difference(present)
    md = pd.Series(1, index=missing).groupby(missing.date).sum() if len(missing) else pd.Series(dtype=int)
    rec = {
        "ym": ym, "rows": n_rows, "cells_total": len(all_cells), "duplicate_rows_in_stadium_cells": n_dup,
        "hours_expected": len(expected), "hours_present": int(len(expected) - len(missing)),
        "hours_missing": int(len(missing)),
        "missing_full_days": ";".join(str(d) for d, c in md.items() if c == 24),
        "missing_partial_days": ";".join(f"{d}({c}h)" for d, c in md.items() if c < 24),
        "speed_out_of_range_rows": int(((st.avg_speed <= 0) | (st.avg_speed >= 200)).sum()),
    }
    for sid, (lat, lon) in STADIUMS.items():
        own = encode(lat, lon, 6)
        s = st[st.stadium_id == sid]
        rec[f"{sid}__own_cell_present"] = own in all_cells
        for r in range(MAX_RING + 1):
            exp_cells = int((cmap[(cmap.stadium_id == sid) & (cmap.ring == r)]).shape[0])
            got = s[s.ring == r].groupby("geohash").datetime_local.nunique()
            rec[f"{sid}__ring{r}_cells"] = f"{len(got)}/{exp_cells}"
            rec[f"{sid}__ring{r}_median_hours"] = int(got.median()) if len(got) else 0
    # Saat dilimi kontrolü için hafta içi saatlik profil (şehir geneli)
    wd = cw[cw.datetime_local.dt.day_of_week < 5]
    prof = wd.groupby(wd.datetime_local.dt.hour).agg(v=("vehicles_city", "mean"), s=("avg_speed_city", "mean"))
    rec["weekday_vehicle_peak_hours"] = [int(h) for h in prof.v.nlargest(3).index]
    rec["weekday_slowest_hours"] = [int(h) for h in prof.s.nsmallest(3).index]
    (OUT_DIR / f"coverage_{ym}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return rec


# ---------------------------------------------------------------------------
# Komutlar
# ---------------------------------------------------------------------------
def month_range(start: str, end: str) -> list[str]:
    return [p.strftime("%Y%m") for p in pd.period_range(start, end, freq="M")]


def cmd_list(args):
    months = list_months()
    print(f"Portalda {len(months)} aylık dosya var: {min(months)} -> {max(months)}")
    allm = month_range(f"{min(months)[:4]}-{min(months)[4:]}", f"{max(months)[:4]}-{max(months)[4:]}")
    gaps = [m for m in allm if m not in months]
    print("Aradaki eksik aylar:", ", ".join(gaps) if gaps else "yok")
    if args.verbose:
        for k, v in months.items():
            print(k, v)


def cmd_run(args):
    cmap = build_cell_map()
    if args.months:
        todo = args.months.split(",")
    else:
        todo = month_range(args.start, args.end)
    urls = {} if args.from_dir else list_months()
    failed = []
    for ym in todo:
        try:
            run_one(ym, args, urls, cmap)
        except Exception as e:  # noqa: BLE001  (bir ay bozuksa gece boyu süren indirme durmasın)
            failed.append(ym)
            print(f"  !! {ym} HATA: {e}", file=sys.stderr)
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            with open(OUT_DIR / "errors.log", "a", encoding="utf-8") as f:
                f.write(f"{pd.Timestamp.now():%Y-%m-%d %H:%M} {ym} {e}\n")
    print("\nBitti." + (f" Hata veren aylar: {', '.join(failed)} (ayrıntı: data/interim/ibb/errors.log)" if failed
                        else " Hata yok."))
    if failed:
        sys.exit(1)  # run_all.py eksik aylarla sonraki adımlara geçmesin diye


def backed_up(name: str) -> bool:
    """manifest.jsonl'de bu dosya için doğrulanmış bir yedek kaydı var mı?"""
    m = BACKUP_DIR / "manifest.jsonl"
    if not m.exists() or not (BACKUP_DIR / (name + ".gz")).exists():
        return False
    recs = [json.loads(x) for x in m.read_text(encoding="utf-8").splitlines() if x.strip()]
    return any(r["file"] == name and r["verified"] for r in recs)


def finish_raw(p: Path, args) -> None:
    """--backup verildiyse: yedek yoksa al ve doğrula; doğrulandıysa açık CSV'yi sil (--keep-raw hariç)."""
    if not args.backup:
        if not args.keep_raw:
            print("  (ham CSV silinmedi: --backup verilmediği için güvenlik amacıyla saklanıyor)")
        return
    if backed_up(p.name):
        ok = True
    else:
        b = backup_and_verify(p)
        ok = b["verified"]
        print(f"  yedek: {b['backup']} ({b['raw_mb']} MB -> {b['gz_mb']} MB), doğrulandı: {ok}")
    if ok and not args.keep_raw:
        p.unlink()
        print("  açık CSV silindi (birebir aynısı data/raw/ibb_backup/ içinde .gz olarak duruyor)")


def run_one(ym, args, urls, cmap):
    """Tek bir ayı indirir (gerekirse), işler, yedekler."""
    raw = RAW_DIR / f"traffic_density_{ym}.csv"
    gz = BACKUP_DIR / f"traffic_density_{ym}.csv.gz"
    if (OUT_DIR / f"coverage_{ym}.json").exists() and not args.force:
        print(f"{ym}: zaten işlenmiş, atlandı (yeniden için --force)")
        if not args.from_dir and raw.exists():
            finish_raw(raw, args)  # örn. test için işlenmiş aylar: yedeği burada alınır
        return
    print(f"{ym}: işleniyor")
    if args.from_dir:
        p = Path(args.from_dir) / f"traffic_density_{ym}.csv"
        if not p.exists():
            print(f"  ! {p} yok, atlandı")
            return
    elif raw.exists():
        p = raw
    elif backed_up(gz.name[:-3]):
        p = gz  # yeniden işleme (--force): 8 GB'ı tekrar indirmek yerine doğrulanmış yedekten oku
        print("  kaynak: doğrulanmış .gz yedeği (indirme yok)")
    else:
        if ym not in urls:
            print(f"  ! {ym} portalda yok, atlandı")
            return
        p = download(urls[ym], raw)
        time.sleep(args.delay)
    t0 = time.time()
    rec = process_month(p, ym, cmap)
    full = [d for d in rec["missing_full_days"].split(";") if d]
    days = ", ".join(full) if len(full) <= 5 else f"{len(full)} gün"
    print(f"  {rec['rows']:,} satır, saat {rec['hours_present']}/{rec['hours_expected']}, "
          f"eksik tam gün: {days or '-'}  ({time.time() - t0:.0f} sn)")
    if not args.from_dir and p == raw:
        finish_raw(p, args)


def cmd_combine(args):
    files = sorted(OUT_DIR.glob("traffic_cells_*.parquet"))
    if not files:
        sys.exit("Önce 'run' komutunu çalıştırın.")
    tc = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    tc.to_parquet(INTERIM / "traffic_cells.parquet", index=False)
    cw = pd.concat([pd.read_parquet(f) for f in sorted(OUT_DIR.glob("citywide_*.parquet"))], ignore_index=True)
    cw.to_parquet(INTERIM / "citywide_hourly.parquet", index=False)
    cov = pd.DataFrame([json.loads(f.read_text(encoding="utf-8")) for f in sorted(OUT_DIR.glob("coverage_*.json"))])
    cov.to_csv(INTERIM / "ibb_coverage.csv", index=False)
    print(f"traffic_cells.parquet: {len(tc):,} satır, {tc.datetime_local.min()} -> {tc.datetime_local.max()}")
    print(f"citywide_hourly.parquet: {len(cw):,} saat")
    show = ["ym", "hours_present", "hours_expected", "missing_full_days"]
    print(cov[show].to_string(index=False))
    own = [c for c in cov.columns if c.endswith("own_cell_present")]
    print("\nStadyumun kendi hücresi veride var mı:")
    print(cov[["ym"] + own].to_string(index=False))


def cmd_tzcheck(args):
    """Bilinen bir maç akşamında stadyum halka 0-1 hızını, aynı ayın aynı hafta günü medyanıyla karşılaştırır.
    DATE_TIME yerel saatse hız düşüşü maç saatinin hemen öncesinde/sonrasında görülmeli.
    UTC olsaydı düşüş 3 saat ERKEN görünürdü (çünkü yerel = UTC+3)."""
    when, hh, sid = args.event.split()
    day = pd.Timestamp(when)
    kick = pd.Timestamp(f"{when} {hh}")
    ym = day.strftime("%Y%m")
    f = OUT_DIR / f"traffic_cells_{ym}.parquet"
    if not f.exists():
        sys.exit(f"{f} yok, önce o ayı işleyin.")
    tc = pd.read_parquet(f)
    tc = tc[(tc.stadium_id == sid) & (tc.ring <= 1)]
    hourly = tc.groupby("datetime_local").avg_speed.mean().rename("speed").reset_index()
    hourly["date"] = hourly.datetime_local.dt.normalize()
    hourly["hour"] = hourly.datetime_local.dt.hour
    same_dow = hourly[(hourly.datetime_local.dt.day_of_week == day.day_of_week) & (hourly.date != day)]
    base = same_dow.groupby("hour").speed.median()
    ev = hourly[hourly.date == day].set_index("hour").speed
    tab = pd.DataFrame({"maç_günü": ev, "normal_medyan": base})
    tab["fark_%"] = (tab["maç_günü"] / tab["normal_medyan"] - 1) * 100
    tab["rel_hour"] = tab.index - kick.hour
    print(f"{sid} halka 0-1, {day.date()} (başlama {hh}). Aynı ayın diğer {day.day_name()} günleriyle kıyas:")
    print(tab.loc[max(0, kick.hour - 6): min(23, kick.hour + 5)].round(1).to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("list"); p.add_argument("-v", "--verbose", action="store_true"); p.set_defaults(fn=cmd_list)
    p = sp.add_parser("run"); p.set_defaults(fn=cmd_run)
    p.add_argument("--start", default="2020-01"); p.add_argument("--end", default="2025-01")
    p.add_argument("--months", help="virgülle ayrılmış YYYYMM listesi (start/end yerine)")
    p.add_argument("--from-dir", help="önceden indirilmiş CSV klasörü (indirme yapmaz)")
    p.add_argument("--backup", action="store_true", help="ham dosyanın doğrulanmış .gz yedeğini al")
    p.add_argument("--keep-raw", action="store_true"); p.add_argument("--force", action="store_true")
    p.add_argument("--delay", type=float, default=2.0, help="indirmeler arası bekleme (sn)")
    p = sp.add_parser("combine"); p.set_defaults(fn=cmd_combine)
    p = sp.add_parser("tzcheck"); p.set_defaults(fn=cmd_tzcheck)
    p.add_argument("--event", required=True, help='"YYYY-MM-DD HH:MM STADIUM_ID", örn. "2023-10-21 20:00 FB"')
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
