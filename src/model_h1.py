"""
model_h1.py - H1 için regresyon modelleri (final aşaması).

Çalıştırma (proje kökünden, .venv aktifken):
    python src/model_h1.py                # hepsi: ana model, açıklayıcı model, sağlamlık, rapor
    python src/model_h1.py --skip-slow    # placebo ve deplasman testini atla (hızlı deneme için)

Fikir (ayrıntılı ve sade anlatım: docs/KOD_ACIKLAMA_model_h1.md)
-----------------------------------------------------------------
Faz 1'de her maç için "maç günü hızı - kontrol günlerinin medyanı" farkını hesaplayıp Wilcoxon ile test
ettik. Burada aynı karşılaştırmayı bir regresyon olarak kuruyoruz. Böylece maç günü ile kontrol günleri
arasında GÜNDEN GÜNE değişen başka farkları (yağmur, sıcaklık, okul tatili, Ramazan/iftar, tatil)
aynı anda düzeltebiliyoruz.

Veri: "yığılmış eşleşmiş panel". Her maç için maç günü + o maçın kontrol günleri, hücre x rel_hour
düzeyinde. Bir satır = (maç, gün, hücre, göreli saat). Sadece halka 0-1 (H1 ana ölçüsü).

M1 (ana model):
    log(hız) = b_pre*MAC_pre + b_during*MAC_during + b_post*MAC_post + kontrol değişkenleri
               + [maç x hücre x rel_hour sabit etkisi] + hata
  - MAC_w = 1 ise satır maç gününe ve w penceresine ait. Kontrol günü satırlarında 0.
  - Sabit etki (FE): her (maç, hücre, göreli saat) grubunun kendi ortalaması. Yani maç günü yalnızca
    AYNI maçın AYNI hücre ve AYNI saatteki kontrol günleriyle karşılaştırılır (Faz 1 ile aynı eşleştirme).
  - b_w log farkıdır. Yüzdeye çevirme: 100 * (exp(b) - 1).
  - Ağırlık: her maç her pencerede eşit ağırlık (analiz birimi maç, KARARLAR.md). Ağırlık yoksa
    çok hücreli stadyumlar (FB 9 hücre) 5 hücreli BJK'dan daha çok sayılırdı. (Sağlamlıkta denenir.)
  - Standart hata maça göre kümelenir (KARARLAR.md). FE grupları maçın içinde olduğu için ek düzeltme
    gerekmez.
  - H1 ailesi: üç pencere, tek yönlü (hız düşer), Holm.

M1-ES (olay çalışması): pencere yerine her rel_hour (-6..+6) için ayrı katsayı. -6..-4 saatleri
  "maç öncesi eğilim" kontrolüdür: orada etki yoksa karşılaştırma güvenilir.

M2 (açıklayıcı, keşifsel): MAC_w değişkenleri maç özellikleriyle çarpılır (etkileşim):
  başlama saati bandı, hafta sonu, derbi, seyircisiz 2020-21 sezonu, stadyum. Katsayılar "bu özellik
  varken etki kaç puan farklı" demektir. BH-FDR ile düzeltilir. 2020-21 sezonu kısıtlamalarla iç içe
  olduğu için nedensel yorum yapılmaz.

Sağlamlık: placebo (+-24 saat), deplasman testi, +-2 hafta kontrol, ortak gün maçları dahil,
  ağırlıksız, km/s ölçeği, 2020-21 hariç, etkinlik olan kontrol günleri dahil/hariç, aya göre kümeleme,
  kontrol değişkensiz model (Faz 1'e en yakın hali).

Girdiler (hepsi data/interim): traffic_cells.parquet, cell_panel.csv, matches.csv, control_days.csv,
  control_days_audit.csv, weather_hourly.csv, calendar.csv, curfews.csv, stadium_hourly.parquet,
  calendar_faz2.csv (collect_calendar_faz2.py), events.csv (collect_events.py; yoksa uyarı verilir).
Çıktılar: data/processed/model_h1_*.csv ve .json, reports/MODEL_H1_RAPORU.md, reports/figures/model_*.png
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests

from build_dataset import INTERIM, PROCESSED, ROOT, event_hours, load_matches, window_hours, window_label

WINDOWS = ("pre", "during", "post")
LABELS = {"pre": "Maç öncesi (-3..-1)", "during": "Maç sırası (0..+1)", "post": "Maç sonrası (+2..+3)"}
KEY = ["match_id", "geohash", "rel_hour"]   # sabit etki grubu: maç x hücre x göreli saat
MIN_CONTROLS = 3                             # Faz 1 ile aynı: baseline için en az 3 kontrol değeri
STADIUMS = ("FB", "BJK", "GS", "IBFK", "KAS")
SHARED = {"BJK": {"KAS"}, "KAS": {"BJK"}}    # ortak hücreler (halka 0-2'de 12; BJK düzeltmesinden önce 8): birinde olan etkinlik ötekini de etkiler
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"

# Kontrol değişkenleri. Hepsi saat (veya gün) düzeyinde değişir, yani maç günü ile kontrol günü
# arasında farklı olabilir. Maç boyunca sabit olan şeyler (stadyum, sezon, hafta günü) FE içinde kalır.
COVARIATES = {
    "precip_mm": "Yağış (mm/saat)",
    "temp_c": "Sıcaklık (°C)",
    "wind_kmh": "Rüzgâr (km/s)",
    "snow": "Kar yağışı var (0/1)",
    "holiday": "Resmi tatil / arife (0/1)",
    "school_holiday": "Okul tatili (0/1)",
    "ramadan": "Ramazan günü (0/1)",
    "pre_iftar": "Ramazan, iftardan önceki saat (0/1)",
    "iftar": "Ramazan, iftar saati (0/1)",
    "city_event": "Şehir geneli etkinlik saati (0/1)",
}


# ---------------------------------------------------------------------------
# 1) Veri hazırlama
# ---------------------------------------------------------------------------
def read_optional(name: str, **kw) -> pd.DataFrame | None:
    f = INTERIM / name
    if not f.exists():
        print(f"  ! {name} yok: ilgili değişkenler 0 kabul edilecek. Önce ilgili collect_ script'ini çalıştırın.")
        return None
    return pd.read_csv(f, **kw)


def load_inputs() -> dict:
    print("Girdiler okunuyor...")
    tc = pd.read_parquet(INTERIM / "traffic_cells.parquet")
    panel = pd.read_csv(INTERIM / "cell_panel.csv", dtype={"stadium_id": str, "geohash": str})
    keep = panel[panel.in_panel & (panel.ring <= 2)][["stadium_id", "geohash", "ring"]]
    cells = tc.merge(keep, on=["stadium_id", "geohash", "ring"], how="inner")[
        ["stadium_id", "geohash", "ring", "datetime_local", "avg_speed"]]
    weather = pd.read_csv(INTERIM / "weather_hourly.csv", parse_dates=["datetime_local"])
    calendar = pd.read_csv(INTERIM / "calendar.csv")
    with (INTERIM / "curfews.csv").open(encoding="utf-8", newline="") as f:
        curfews = list(csv.DictReader(f))
    cal2 = read_optional("calendar_faz2.csv")
    events = read_optional("events.csv")
    if events is not None:
        events["start_local"] = pd.to_datetime(events.start_local)
        events["end_local"] = pd.to_datetime(events.end_local)
    all_matches = pd.read_csv(INTERIM / "matches.csv", dtype={"match_id": str, "stadium_id": str},
                              parse_dates=["kickoff_local"])
    return dict(tc=tc, panel=panel, cells=cells, weather=weather, calendar=calendar, curfews=curfews,
                cal2=cal2, events=events, matches=load_matches(), all_matches=all_matches,
                controls=pd.read_csv(INTERIM / "control_days.csv", dtype={"match_id": str}),
                controls_2w=pd.read_csv(INTERIM / "control_days_2weeks.csv", dtype={"match_id": str}),
                audit=pd.read_csv(INTERIM / "control_days_audit.csv", dtype={"match_id": str}),
                audit_2w=pd.read_csv(INTERIM / "control_days_audit_2weeks.csv", dtype={"match_id": str}))


def stadium_event_dates(events: pd.DataFrame | None) -> set[tuple[str, pd.Timestamp]]:
    """(stadyum, tarih) çiftleri: o gün o stadyumda (veya ortak hücreli komşusunda) başka bir etkinlik var.
    Bu günler kontrol günü olarak kullanılmaz, çünkü baseline'ı aşağı çeker (etkiyi küçük gösterir)."""
    if events is None:
        return set()
    out = set()
    for r in events[events.stadium_id.isin(STADIUMS)].itertuples(index=False):
        day = pd.Timestamp(r.start_local).normalize()
        for sid in {r.stadium_id} | SHARED.get(r.stadium_id, set()):
            out.add((sid, day))
    return out


def drop_event_controls(controls: pd.DataFrame, matches: pd.DataFrame, ev_dates: set) -> tuple[pd.DataFrame, int]:
    """Etkinlik olan kontrol günlerini çıkarır. Pencere gece yarısını geçebileceği için pencerenin
    dokunduğu tüm tarihlere bakılır."""
    if not ev_dates:
        return controls, 0
    c = controls.merge(matches[["match_id", "stadium_id", "kickoff_local"]], on="match_id", how="left")
    bad = []
    for r in c.itertuples(index=False):
        clock = r.kickoff_local - r.kickoff_local.normalize()
        days = {h.normalize() for h in window_hours(pd.Timestamp(r.control_date) + clock)}
        bad.append(any((r.stadium_id, d) in ev_dates for d in days))
    bad = np.array(bad, dtype=bool)
    return controls[~bad].reset_index(drop=True), int(bad.sum())


def stacked_panel(events_df: pd.DataFrame, controls: pd.DataFrame, cells: pd.DataFrame,
                  rings=(0, 1), rel_hours=range(-6, 7)) -> pd.DataFrame:
    """Maç (veya sahte olay) günleri + kontrol günleri, hücre x rel_hour düzeyinde.

    build_dataset.build_effects ile aynı eşleştirme kuralı: bir (maç, hücre, rel_hour) grubu,
    maç günü değeri VAR ve en az 3 kontrol günü değeri varsa kullanılır. Böylece M1'in karşılaştırması
    Faz 1'deki fark hesabıyla aynı hücre-saatlere dayanır.
    """
    ev = event_hours(events_df, controls)
    ev = ev[ev.rel_hour.isin(list(rel_hours))]
    x = ev.merge(cells[cells.ring.isin(rings)], on=["stadium_id", "datetime_local"], how="inner")
    x["is_match"] = (x.kind == "match").astype(int)
    g = x.groupby(KEY).is_match
    n_match, n_all = g.transform("sum"), g.transform("size")
    x = x[(n_match == 1) & (n_all - n_match >= MIN_CONTROLS)].copy()
    return x.reset_index(drop=True)


def iftar_flags(x: pd.DataFrame, cal2: pd.DataFrame | None) -> pd.DataFrame:
    """İftar saati kutusu ve bir önceki kutu. Örn. iftar 19:47 ise 19:00 kutusu 'iftar', 18:00 kutusu
    'pre_iftar'. (Kutunun içinde iftar varsa o saat 'iftar' sayılır.)"""
    x["ramadan"] = 0
    x["iftar"] = 0
    x["pre_iftar"] = 0
    if cal2 is None:
        return x
    c = cal2.copy()
    c["date"] = pd.to_datetime(c.date)
    c = c[c.ramadan == 1]
    iftar_hour = (pd.to_datetime(c.date.dt.strftime("%Y-%m-%d") + " " + c.iftar_local).dt.floor("h"))
    iftar_bins = set(iftar_hour)
    pre_bins = set(iftar_hour - pd.Timedelta(hours=1))
    day = x.datetime_local.dt.normalize()
    x["ramadan"] = day.isin(set(c.date)).astype(int)
    x["iftar"] = x.datetime_local.isin(iftar_bins).astype(int)
    x["pre_iftar"] = x.datetime_local.isin(pre_bins).astype(int)
    return x


def add_covariates(x: pd.DataFrame, inp: dict) -> pd.DataFrame:
    w = inp["weather"][["stadium_id", "datetime_local", "precipitation", "temperature_2m",
                        "wind_speed_10m", "snowfall"]]
    x = x.merge(w, on=["stadium_id", "datetime_local"], how="left")
    miss = x[["precipitation", "temperature_2m"]].isna().any(axis=1).mean()
    if miss > 0:
        print(f"  ! hava verisi eksik satır oranı {miss:.2%}; bu satırlar modelden çıkar")
        x = x.dropna(subset=["precipitation", "temperature_2m", "wind_speed_10m", "snowfall"])
    x = x.rename(columns={"precipitation": "precip_mm", "temperature_2m": "temp_c", "wind_speed_10m": "wind_kmh"})
    x["snow"] = (x.snowfall > 0).astype(int)

    # Takvim: saat kutusunun KENDİ tarihi kullanılır (gece yarısını geçen pencereler için doğru gün)
    hour_day = x.datetime_local.dt.normalize()
    cal = inp["calendar"].copy()
    cal["date"] = pd.to_datetime(cal.date)
    hol = set(cal.loc[(cal.is_public_holiday == 1) | (cal.is_arife == 1), "date"])
    x["holiday"] = hour_day.isin(hol).astype(int)
    if inp["cal2"] is not None:
        c2 = inp["cal2"].copy()
        c2["date"] = pd.to_datetime(c2.date)
        x["school_holiday"] = hour_day.isin(set(c2.loc[c2.school_holiday == 1, "date"])).astype(int)
    else:
        x["school_holiday"] = 0
    x = iftar_flags(x, inp["cal2"])

    # Şehir geneli etkinlik (ör. İstanbul Maratonu yol kapamaları): saat kutusu etkinlik aralığıyla kesişiyorsa 1
    x["city_event"] = 0
    ev = inp["events"]
    if ev is not None:
        city = ev[ev.stadium_id.eq("CITY")]
        for r in city.itertuples(index=False):
            hit = (x.datetime_local < r.end_local) & (x.datetime_local + pd.Timedelta(hours=1) > r.start_local)
            x.loc[hit, "city_event"] = 1
    x["y"] = np.log(x.avg_speed.clip(lower=1))
    return x


def add_match_attributes(x: pd.DataFrame, events_df: pd.DataFrame) -> pd.DataFrame:
    """M2 için maç özellikleri (maç boyunca sabit)."""
    m = events_df[["match_id", "kickoff_local"] + [c for c in ("is_derby", "fans_allowed", "season")
                                                    if c in events_df]].copy()
    hour = m.kickoff_local.dt.hour
    m["band_early"] = (hour <= 17).astype(int)        # 13:00-17:59 başlama
    m["band_late"] = (hour >= 20).astype(int)         # 20:00 ve sonrası; referans 19:00-19:59
    m["weekend"] = (m.kickoff_local.dt.day_of_week >= 5).astype(int)
    m["no_fans"] = (m.fans_allowed.fillna(1).astype(int) == 0).astype(int) if "fans_allowed" in m else 0
    return x.merge(m.drop(columns=["kickoff_local", "fans_allowed"], errors="ignore"), on="match_id", how="left")


def window_dummies(x: pd.DataFrame) -> list[str]:
    for w in WINDOWS:
        x[f"MAC_{w}"] = ((x.is_match == 1) & (x.window == w)).astype(float)
    return [f"MAC_{w}" for w in WINDOWS]


def hour_dummies(x: pd.DataFrame) -> list[str]:
    cols = []
    for k in range(-6, 7):
        c = f"MAC_h{k:+d}"
        x[c] = ((x.is_match == 1) & (x.rel_hour == k)).astype(float)
        cols.append(c)
    return cols


# ---------------------------------------------------------------------------
# 2) Tahmin: sabit etkili ağırlıklı en küçük kareler (within / demeaning)
# ---------------------------------------------------------------------------
def match_weights(x: pd.DataFrame, by: str) -> pd.Series:
    """Her maçın her pencerede (veya saatte) toplam ağırlığı 1 olsun diye: 1 / o maçın o penceredeki
    grup sayısı. Ağırlık grubun içinde sabit, bu yüzden grup ortalaması çıkarma işlemi bozulmaz."""
    n = x.drop_duplicates(KEY).groupby(["match_id", by]).size().rename("n_groups")
    return 1.0 / x[["match_id", by]].merge(n, left_on=["match_id", by], right_index=True, how="left").n_groups


def fit_fe(x: pd.DataFrame, regressors: list[str], *, y: str = "y", weights: pd.Series | None = None,
           cluster: str = "match_id"):
    """Sabit etkili regresyon. Adımlar:
      1) her değişkenden (y dahil) kendi (maç, hücre, rel_hour) grubunun ortalamasını çıkar,
      2) kalanlarla ağırlıklı OLS kur (sabit terim yok, grup ortalaması onu zaten aldı),
      3) standart hatayı kümelere (varsayılan: maç) göre hesapla.
    Grup içinde hiç değişmeyen değişkenler (ör. bütün günleri tatil olan) otomatik çıkarılır."""
    cols = list(dict.fromkeys(regressors + [y]))
    data = x[cols].astype(float)
    demeaned = data - data.groupby([x[k] for k in KEY]).transform("mean")
    keep = [c for c in regressors if demeaned[c].abs().max() > 1e-12]
    dropped = [c for c in regressors if c not in keep]
    w = np.ones(len(x)) if weights is None else np.asarray(weights, float)
    groups = pd.factorize(x[cluster])[0]
    res = sm.WLS(demeaned[y], demeaned[keep], weights=w).fit(cov_type="cluster", cov_kwds={"groups": groups})
    res.dropped_terms = dropped
    res.n_clusters = int(groups.max() + 1)
    return res


def coef_table(res, terms: list[str], *, log_scale: bool = True, one_sided: bool = False) -> pd.DataFrame:
    ci = res.conf_int()
    rows = []
    for t in terms:
        if t not in res.params:
            continue
        b, se = res.params[t], res.bse[t]
        p_two = res.pvalues[t]
        row = dict(term=t, coef=b, se=se, ci_low=ci.loc[t, 0], ci_high=ci.loc[t, 1], p_two_sided=p_two)
        if one_sided:   # H1 yönü: hız DÜŞER (b < 0)
            row["p_one_sided"] = p_two / 2 if b < 0 else 1 - p_two / 2
        if log_scale:
            row.update(effect_pct=100 * np.expm1(b), effect_pct_low=100 * np.expm1(ci.loc[t, 0]),
                       effect_pct_high=100 * np.expm1(ci.loc[t, 1]))
        rows.append(row)
    out = pd.DataFrame(rows)
    out["n_rows"] = int(res.nobs)
    out["n_clusters"] = res.n_clusters
    return out


# ---------------------------------------------------------------------------
# 3) Modeller
# ---------------------------------------------------------------------------
def prepare(events_df, controls, inp, rings=(0, 1), rel_hours=range(-3, 4)):
    x = stacked_panel(events_df, controls, inp["cells"], rings, rel_hours)
    x = add_covariates(x, inp)
    return add_match_attributes(x, events_df)


def run_window_model(x, *, covars=True, weighted=True, y="y", cluster="match_id", extra=()):
    terms = window_dummies(x)
    regs = terms + list(extra) + (list(COVARIATES) if covars else [])
    wts = match_weights(x, "window") if weighted else None
    res = fit_fe(x, regs, y=y, weights=wts, cluster=cluster)
    return res, terms


def h1_family(tab: pd.DataFrame) -> pd.DataFrame:
    tab = tab.copy()
    tab["p_holm"] = multipletests(tab.p_one_sided, method="holm")[1]
    return tab


def summarize_scenario(name, x, res, terms, log_scale=True, alternative="less"):
    t = coef_table(res, terms, log_scale=log_scale, one_sided=True)
    t.insert(0, "scenario", name)
    t["window"] = t.term.str.replace("MAC_", "", regex=False)
    t["n_matches"] = x.match_id.nunique()
    if alternative == "two-sided":
        t["p_holm"] = multipletests(t.p_two_sided, method="holm")[1]
    else:
        t["p_holm"] = multipletests(t.p_one_sided, method="holm")[1]
    t["alternative"] = alternative
    return t


def heterogeneity(x):
    """M2: MAC_w x moderatör etkileşimleri. Referans maç: FB, 19:00 bandı, hafta içi, derbi değil, seyircili."""
    base = window_dummies(x)
    mods = ["band_early", "band_late", "weekend", "is_derby", "no_fans"]
    for s in STADIUMS[1:]:
        x[f"st_{s}"] = (x.stadium_id == s).astype(int)
        mods.append(f"st_{s}")
    inter = []
    for w in WINDOWS:
        for mname in mods:
            c = f"MAC_{w}:{mname}"
            x[c] = x[f"MAC_{w}"] * x[mname]
            inter.append(c)
    res = fit_fe(x, base + inter + list(COVARIATES), weights=match_weights(x, "window"))
    t = coef_table(res, base + inter, log_scale=True)
    t["window"] = t.term.str.extract(r"MAC_(\w+?)(?::|$)")[0]
    t["moderator"] = t.term.str.extract(r":(.+)$")[0].fillna("(referans maç)")
    is_int = t.moderator != "(referans maç)"
    t["q_bh_fdr"] = np.nan
    t.loc[is_int, "q_bh_fdr"] = multipletests(t.loc[is_int, "p_two_sided"], method="fdr_bh")[1]
    # Etkileşim katsayıları yüzde PUAN farkına yakın okunur: 100*b (log farkı)
    t["diff_pct_points"] = np.where(is_int, 100 * t.coef, np.nan)
    return t, res


def stadium_effects(x):
    """Her stadyum için ayrı pencere etkisi (MAC_w x stadyum, ortak bir MAC_w terimi olmadan)."""
    window_dummies(x)
    terms = []
    for s in STADIUMS:
        for w in WINDOWS:
            c = f"MAC_{w}@{s}"
            x[c] = x[f"MAC_{w}"] * (x.stadium_id == s)
            terms.append(c)
    res = fit_fe(x, terms + list(COVARIATES), weights=match_weights(x, "window"))
    t = coef_table(res, terms, one_sided=True)
    t["window"] = t.term.str.extract(r"MAC_(\w+)@")[0]
    t["stadium_id"] = t.term.str.extract(r"@(\w+)$")[0]
    t["n_matches"] = t.stadium_id.map(x.groupby("stadium_id").match_id.nunique())
    return t


def event_study(events_df, controls, inp):
    x = prepare(events_df, controls, inp, rel_hours=range(-6, 7))
    terms = hour_dummies(x)
    res = fit_fe(x, terms + list(COVARIATES), weights=match_weights(x, "rel_hour"))
    t = coef_table(res, terms)
    t["rel_hour"] = t.term.str.replace("MAC_h", "", regex=False).astype(int)
    lead = [c for c in (f"MAC_h{k:+d}" for k in (-6, -5, -4)) if c in res.params]
    names = list(res.params.index)
    R = np.zeros((len(lead), len(names)))
    for i, c in enumerate(lead):
        R[i, names.index(c)] = 1.0          # kısıt: bu katsayı = 0
    joint = res.wald_test(R, scalar=True)
    info = {"lead_joint_wald_p": float(joint.pvalue), "lead_hours": [-6, -5, -4]}

    # Aynı olay çalışması her stadyum için ayrı: öncü saatlerdeki düşüş nereden geliyor?
    st_terms = []
    for s in STADIUMS:
        for h in terms:
            c = f"{h}@{s}"
            x[c] = x[h] * (x.stadium_id == s)
            st_terms.append(c)
    res_s = fit_fe(x, st_terms + list(COVARIATES), weights=match_weights(x, "rel_hour"))
    ts = coef_table(res_s, st_terms)
    ts["stadium_id"] = ts.term.str.split("@").str[1]
    ts["rel_hour"] = ts.term.str.extract(r"h([+-]\d+)")[0].astype(int)
    t["stadium_id"] = "ALL"
    return pd.concat([t, ts], ignore_index=True), info


# ---------------------------------------------------------------------------
# 4) Sahte olaylar: placebo ve deplasman
# ---------------------------------------------------------------------------
def select_pseudo_controls(pseudo: pd.DataFrame, inp: dict, blackout: set) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sahte olaylar (placebo / deplasman) için Emre'nin control_days.select_controls fonksiyonu,
    gerçek maç günleri yasaklı tarih olarak verilerek kullanılır (aynı kurallar)."""
    from control_days import select_controls
    sh = pd.read_parquet(INTERIM / "stadium_hourly.parquet")
    cd, audit, _ = select_controls(pseudo, sh, inp["calendar"], inp["curfews"], blackout_dates=blackout)
    return pd.DataFrame(cd, columns=["match_id", "control_date", "week_offset"]), pd.DataFrame(audit)


def ordinary_day(row, actual_dates: set, holidays: set, known: set, own_dates: set | None = None) -> str:
    dates = {h.date() for h in window_hours(row.kickoff_local)}
    if not dates.issubset(known):
        return "outside_calendar"
    if dates & (own_dates if own_dates is not None else actual_dates):
        return "actual_stadium_match_day"
    if dates & holidays:
        return "holiday_or_arife"
    return ""


def calendar_sets(inp):
    cal = inp["calendar"]
    known = set(pd.to_datetime(cal.date).dt.date)
    hol = set(pd.to_datetime(cal.loc[(cal.is_public_holiday == 1) | (cal.is_arife == 1), "date"]).dt.date)
    return known, hol


def placebo_runs(inp: dict, main_ids: set) -> tuple[list[pd.DataFrame], pd.DataFrame]:
    """+-24 saat placebo: maçlar bir gün ileri/geri kaydırılır. Emre'nin analyze_h1.py kurallarıyla aynı."""
    m = inp["matches"]
    actual = set(m.date.dt.date)
    known, hol = calendar_sets(inp)
    ev_dates = stadium_event_dates(inp["events"])
    out, audits = [], []
    for shift in (-24, 24):
        name = "placebo_minus24" if shift < 0 else "placebo_plus24"
        p = m[m.match_id.isin(main_ids)].copy()
        p["kickoff_local"] = p.kickoff_local + pd.Timedelta(hours=shift)
        p["date"] = p.kickoff_local.dt.normalize()
        reason = p.apply(lambda r: ordinary_day(r, actual, hol, known), axis=1)
        reason[(reason == "") & p.apply(lambda r: (r.stadium_id, r.date) in ev_dates, axis=1)] = "stadium_event_day"
        audits.append(pd.DataFrame({"scenario": name, "match_id": p.match_id, "reason": reason}))
        p = p[reason == ""]
        cd, audit = select_pseudo_controls(p, inp, actual)
        cd, _ = drop_event_controls(cd, p, ev_dates)
        print(f"  {name}: {len(p)} sıradan sahte gün, {cd.match_id.nunique()} tanesi kontrol günüyle eşleşti")
        x = prepare(p, cd, inp)
        res, terms = run_window_model(x)
        out.append(summarize_scenario(name, x, res, terms, alternative="two-sided"))
    return out, pd.concat(audits, ignore_index=True)


def away_events(inp: dict) -> pd.DataFrame:
    """Deplasman testi: 5 takım deplasmandayken, maç saatinde KENDİ stadyumlarının hücreleri.
    Takım adı -> stadyum eşlemesi matches.csv'deki iç saha maçlarından çıkarılır."""
    allm = inp["all_matches"]
    home = allm[allm.stadium_id.isin(STADIUMS)]
    team_stadium = dict(zip(home.home_team, home.stadium_id))
    a = allm[allm.away_team.isin(team_stadium)].copy()
    a["stadium_id"] = a.away_team.map(team_stadium)
    a["match_id"] = "A" + a.match_id.astype(str)
    a["date"] = a.kickoff_local.dt.normalize()
    a["overlap_same_day"] = 0
    a["is_derby"] = a.home_team.isin(team_stadium).astype(int) * a.is_derby.fillna(0).astype(int)
    return a


def away_run(inp: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    a = away_events(inp)
    m = inp["matches"]
    actual = set(m.date.dt.date)
    known, hol = calendar_sets(inp)
    ev_dates = stadium_event_dates(inp["events"])
    # Stadyumun kendisinde (veya ortak hücreli komşusunda) o gün maç varsa deplasman olayı kullanılmaz
    own = {sid: set(m.loc[m.stadium_id.isin({sid} | SHARED.get(sid, set())), "date"].dt.date) for sid in STADIUMS}
    reason = a.apply(lambda r: ordinary_day(r, actual, hol, known, own[r.stadium_id]), axis=1)
    reason[(reason == "") & a.apply(lambda r: (r.stadium_id, r.date) in ev_dates, axis=1)] = "stadium_event_day"
    audit = pd.DataFrame({"match_id": a.match_id, "stadium_id": a.stadium_id, "kickoff_local": a.kickoff_local,
                          "home_team": a.home_team, "reason": reason})
    a = a[reason == ""]
    cd, sel = select_pseudo_controls(a, inp, actual)
    cd, _ = drop_event_controls(cd, a, ev_dates)
    audit = audit.merge(sel[["match_id", "retained", "n_controls", "exclusion_reason"]], on="match_id", how="left")
    print(f"  deplasman: {len(a)} sıradan gün, {cd.match_id.nunique()} tanesi kontrol günüyle eşleşti")
    x = prepare(a, cd, inp)
    res, terms = run_window_model(x)
    t = summarize_scenario("away_match", x, res, terms, alternative="two-sided")
    by = stadium_effects(x)
    by.insert(0, "scenario", "away_match")
    return t, by, audit


# ---------------------------------------------------------------------------
# 5) Ana akış
# ---------------------------------------------------------------------------
def main_sample(inp, audit_name="audit"):
    a = inp[audit_name]
    return set(a.loc[a.eligible_h1 == 1, "match_id"]), set(a.loc[a.retained == 1, "match_id"])


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "missing"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip-slow", action="store_true", help="placebo ve deplasman testini atla")
    ap.add_argument("--no-report", action="store_true", help="rapor ve şekilleri yazma")
    args = ap.parse_args()
    inp = load_inputs()
    m = inp["matches"]
    ids, retained = main_sample(inp)
    ev_dates = stadium_event_dates(inp["events"])

    controls, n_dropped = drop_event_controls(inp["controls"], m, ev_dates)
    print(f"H1 örneklemi: {len(ids)} maç. Etkinlik nedeniyle çıkarılan kontrol günü: {n_dropped}")
    main_m = m[m.match_id.isin(ids)]
    x = prepare(main_m, controls, inp)
    print(f"Model tablosu: {len(x):,} satır, {x.match_id.nunique()} maç, "
          f"{x.drop_duplicates(KEY).shape[0]:,} FE grubu")

    # --- M0 ve M1
    results = []
    res0, terms = run_window_model(x, covars=False)
    results.append(summarize_scenario("M0_no_covariates", x, res0, terms))
    res1, terms = run_window_model(x)
    m1 = summarize_scenario("M1_main", x, res1, terms)
    results.append(m1)
    cov = coef_table(res1, list(COVARIATES))
    cov["label"] = cov.term.map(COVARIATES)
    cov["dropped"] = False
    for c in res1.dropped_terms:
        cov = pd.concat([cov, pd.DataFrame([{"term": c, "label": COVARIATES.get(c, c), "dropped": True}])])
    print("\nM1 (ana model), halka 0-1:")
    print(m1[["window", "n_matches", "effect_pct", "effect_pct_low", "effect_pct_high", "p_one_sided", "p_holm"]]
          .round(4).to_string(index=False))
    if res1.dropped_terms:
        print(f"  grup içinde değişmediği için çıkarılan değişkenler: {res1.dropped_terms}")

    # --- km/s ölçeğinde aynı model (yorum kolaylığı için)
    res_k, terms = run_window_model(x, y="avg_speed")
    results.append(summarize_scenario("M1_kmh_scale", x, res_k, terms, log_scale=False))

    # --- olay çalışması
    es, es_info = event_study(main_m, controls, inp)
    print(f"\nOlay çalışması: -6..-4 saatleri birlikte 0 mı? Wald p = {es_info['lead_joint_wald_p']:.4f}")

    # --- stadyum ve M2
    st = stadium_effects(x.copy())
    het, _ = heterogeneity(x.copy())

    # --- sağlamlık
    rob = []

    def again(name, xx, **kw):
        r, tt = run_window_model(xx, **kw)
        rob.append(summarize_scenario(name, xx, r, tt, log_scale=kw.get("y", "y") == "y"))

    again("R_unweighted", x, weighted=False)
    x["year_month"] = x.kickoff_local.dt.strftime("%Y-%m")
    again("R_cluster_month", x, cluster="year_month")
    again("R_drop_2020_21", x[x.season != "2020-21"].copy())
    if n_dropped:
        xe = prepare(main_m, inp["controls"], inp)
        again("R_keep_event_controls", xe)
    ids_ov = retained
    again("R_include_overlap", prepare(m[m.match_id.isin(ids_ov)], controls, inp))
    ids2, _ = main_sample(inp, "audit_2w")
    c2, _ = drop_event_controls(inp["controls_2w"], m, ev_dates)
    again("R_controls_2weeks", prepare(m[m.match_id.isin(ids2)], c2, inp))
    again("R_ring2_spillover", prepare(main_m, controls, inp, rings=(2,)))
    rob = pd.concat(rob, ignore_index=True)

    slow, placebo_audit, away_by, away_audit = [], None, None, None
    if not args.skip_slow:
        print("\nPlacebo (+-24 saat) ve deplasman testi (birkaç dakika sürebilir)...")
        pl, placebo_audit = placebo_runs(inp, ids)
        aw, away_by, away_audit = away_run(inp)
        slow = pl + [aw]
    robust = pd.concat([pd.concat(results, ignore_index=True), rob] + slow, ignore_index=True)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    robust.to_csv(PROCESSED / "model_h1_results.csv", index=False)
    cov.to_csv(PROCESSED / "model_h1_covariates.csv", index=False)
    es.to_csv(PROCESSED / "model_h1_event_study.csv", index=False)
    st.to_csv(PROCESSED / "model_h1_stadium.csv", index=False)
    het.to_csv(PROCESSED / "model_h1_heterogeneity.csv", index=False)
    if placebo_audit is not None:
        placebo_audit.to_csv(PROCESSED / "model_h1_placebo_audit.csv", index=False)
        away_audit.to_csv(PROCESSED / "model_h1_away_audit.csv", index=False)
        away_by.to_csv(PROCESSED / "model_h1_away_stadium.csv", index=False)

    phase1 = pd.read_csv(PROCESSED / "match_effects.csv", dtype={"match_id": str})
    phase1 = phase1[(phase1.ring_group == "r01") & phase1.match_id.isin(ids)]
    phase1_summary = phase1.groupby("window").agg(median_pct=("diff_pct", "median"), mean_pct=("diff_pct", "mean"))

    manifest = {
        "n_h1_matches": len(ids), "n_rows_main": int(len(x)), "n_fe_groups": int(x.drop_duplicates(KEY).shape[0]),
        "event_controls_dropped": n_dropped, "covariates_dropped_no_variation": res1.dropped_terms,
        "event_study": es_info, "phase1_r01": phase1_summary.round(4).to_dict(),
        "events_file": (INTERIM / "events.csv").exists(), "calendar_faz2_file": (INTERIM / "calendar_faz2.csv").exists(),
        "versions": {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__,
                     "statsmodels": statsmodels.__version__},
        "inputs_sha256": {n: sha(INTERIM / n) for n in ["traffic_cells.parquet", "cell_panel.csv", "matches.csv",
                          "control_days.csv", "control_days_audit.csv", "weather_hourly.csv", "calendar.csv",
                          "calendar_faz2.csv", "events.csv", "curfews.csv"]},
    }
    (PROCESSED / "model_h1_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.no_report:
        return
    from report_model_h1 import make_figures, write_report
    make_figures(robust, es, st, het, away_by)
    write_report(robust, cov, es, es_info, st, het, manifest, away_by)
    print("\nBitti. Sonuçlar: data/processed/model_h1_*.csv, rapor: reports/MODEL_H1_RAPORU.md")


if __name__ == "__main__":
    main()
