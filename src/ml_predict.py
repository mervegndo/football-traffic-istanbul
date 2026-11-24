"""
ml_predict.py - Makine öğrenmesi: maç bilgisi trafik tahminini ne kadar iyileştiriyor? (final aşaması)

Çalıştırma (proje kökünden, .venv aktifken):
    python src/ml_predict.py

Soru
----
Regresyon modeli (model_h1.py) "maç günü hız kaç % düşüyor?" sorusunu cevapladı (nedensel tarafa yakın).
Bu dosya başka bir soruyu cevaplıyor: "Bir trafik tahmin sistemi maç takvimini bilseydi, stadyum çevresindeki
hız tahmini ne kadar iyileşirdi?" (tahmin tarafı). Olug ve ark. (2024) aynı İBB verisini kullanıyor ama maç
bilgisi yok; değerlendirme protokolü Korkmaz ve ark. (2026) ile aynı mantıkta (yıllara göre ileri doğrulama,
LightGBM, SHAP, eşleştirilmiş test).

Veri: stadyum x saat (5 stadyum, 2020-08 .. 2025-01). Hedef: halka 0-1 ortalama hız (km/s,
stadium_hourly.parquet: speed_r01). Hücre kapsamı < %80 olan saatler çıkarılır.

Modeller (hepsi aynı eğitim/test bölmeleriyle):
  B0  Tarihsel ortalama: eğitim döneminde aynı stadyum x hafta günü x saatin ortalaması.
  B1  Geçen hafta aynı saat (mevsimsel naif): 168 saat önceki hız.
  ML-B  LightGBM, maç bilgisi YOK: takvim, hava, tatil, Ramazan/iftar, sokağa çıkma, gecikmeli hızlar.
  ML-M  LightGBM, aynı özellikler + maç bilgisi: bu saatte bu stadyumda maç var mı, başlamaya göre kaçıncı
        saat (rel_hour), derbi, seyirci var mı, başlama saati, ayrıca stadyumdaki diğer etkinlikler.

  ML-B ile ML-M arasındaki TEK fark maç özellikleri. İkisinin hata farkı = maç bilgisinin tahmine katkısı.

Gecikmeli hızlar (lag) tahmin anında bilinebilecek bilgilerdir: 24 saat önce ve 168 saat (1 hafta) önceki hız,
son 4 haftanın aynı saat medyanı. 1 saat önceki hız KULLANILMAZ: maç anında maçın etkisini zaten içerir ve
"bir gün önceden planlama" senaryosuna uymaz.

Değerlendirme: yıllara göre ileri doğrulama (rolling origin):
  Kat 1: eğitim 2020-08 .. 2022-12, test 2023.
  Kat 2: eğitim 2020-08 .. 2023-12, test 2024-01 .. 2025-01.
  Ölçüler: MAE, RMSE, R² (bütün saatler, maç penceresi saatleri -3..+3, maç sonrası +2..+3).
  Maç bazında eşleştirilmiş karşılaştırma: her test maçı için pencere MAE'si (ML-B) - (ML-M).
  Wilcoxon işaretli sıra testi (tek yönlü: ML-M daha iyi) ve maçlar üzerinden bootstrap %95 GA.

Yorumlama (SHAP): LightGBM'in kendi TreeSHAP'i (pred_contrib=True). Her tahmin = ortalama + özelliklerin
katkıları toplamı. Maç özelliklerinin rel_hour'a göre ortalama katkısı, regresyondaki olay çalışmasıyla
karşılaştırılır (iki farklı yöntem aynı şekli veriyor mu?).

Çıktılar: data/processed/ml_*.csv, ml_manifest.json, reports/figures/ml_*.png, reports/ML_RAPORU.md
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import INTERIM, PROCESSED, ROOT, load_matches  # noqa: E402

STADIUMS = ("FB", "BJK", "GS", "IBFK", "KAS")
SHARED = {"BJK": {"KAS"}, "KAS": {"BJK"}}
START, END = pd.Timestamp("2020-08-01"), pd.Timestamp("2025-02-01")
MIN_COVERAGE = 0.8
SEED = 20261124
FOLDS = [
    ("Kat 1 (test 2023)", pd.Timestamp("2023-01-01"), pd.Timestamp("2024-01-01")),
    ("Kat 2 (test 2024-01..2025-01)", pd.Timestamp("2024-01-01"), END),
]
REL_RANGE = range(-6, 7)
WINDOW_REL = range(-3, 4)            # H1 pencereleri: -3..+3
POST_REL = (2, 3)

BASE_FEATURES = [
    "stadium", "hour", "dow", "month", "is_weekend", "t_years",
    "holiday", "arife", "school_holiday", "ramadan", "iftar", "pre_iftar", "curfew",
    "temp_c", "precip_mm", "wind_kmh", "snow",
    "lag24", "lag168", "lag_4w_median",
]
MATCH_FEATURES = ["match_here", "rel_hour", "is_derby", "fans", "kickoff_hour", "other_event_here"]
LGB_PARAMS = dict(objective="regression_l1", learning_rate=0.05, num_leaves=63, min_data_in_leaf=40,
                  feature_fraction=0.9, bagging_fraction=0.9, bagging_freq=1, lambda_l2=1.0,
                  seed=SEED, deterministic=True, force_row_wise=True, num_threads=4, verbose=-1)
N_ROUNDS = 1000


# ---------------------------------------------------------------------------
# 1) Veri tablosu
# ---------------------------------------------------------------------------
def hourly_flags_from_intervals(hours: pd.Series, intervals: list[tuple[pd.Timestamp, pd.Timestamp]]) -> np.ndarray:
    """Saat kutusu [h, h+1) bir aralıkla kesişiyorsa 1."""
    out = np.zeros(len(hours), dtype=int)
    hv = hours.to_numpy()
    one = np.timedelta64(1, "h")
    for s, e in intervals:
        out |= ((hv < np.datetime64(e)) & (hv + one > np.datetime64(s))).astype(int)
    return out


def build_table() -> tuple[pd.DataFrame, pd.DataFrame]:
    sh = pd.read_parquet(INTERIM / "stadium_hourly.parquet")
    sh = sh[(sh.datetime_local >= START - pd.Timedelta(days=35)) & (sh.datetime_local < END)]
    d = sh[["datetime_local", "stadium_id", "coverage", "speed_r01"]].rename(columns={"speed_r01": "speed"})
    d.loc[d.coverage < MIN_COVERAGE, "speed"] = np.nan

    # Gecikmeli hızlar: her stadyumun tam saat dizisi üzerinde kaydırma
    full = []
    for s, g in d.groupby("stadium_id"):
        g = g.set_index("datetime_local").asfreq("h")
        g["stadium_id"] = s
        g["lag24"] = g.speed.shift(24)
        g["lag168"] = g.speed.shift(168)
        g["lag_4w_median"] = pd.concat([g.speed.shift(168 * k) for k in range(1, 5)], axis=1).median(axis=1)
        full.append(g.reset_index())
    d = pd.concat(full, ignore_index=True)
    d = d[(d.datetime_local >= START) & (d.datetime_local < END)].copy()

    t = d.datetime_local
    d["stadium"] = d.stadium_id.map({s: i for i, s in enumerate(STADIUMS)})
    d["hour"], d["dow"], d["month"] = t.dt.hour, t.dt.day_of_week, t.dt.month
    d["is_weekend"] = (d.dow >= 5).astype(int)
    d["t_years"] = (t - START).dt.total_seconds() / (365.25 * 86400)
    day = t.dt.normalize()

    cal = pd.read_csv(INTERIM / "calendar.csv", parse_dates=["date"])
    d["holiday"] = day.isin(set(cal.date[cal.is_public_holiday == 1])).astype(int)
    d["arife"] = day.isin(set(cal.date[cal.is_arife == 1])).astype(int)
    c2 = pd.read_csv(INTERIM / "calendar_faz2.csv", parse_dates=["date"])
    d["school_holiday"] = day.isin(set(c2.date[c2.school_holiday == 1])).astype(int)
    d["ramadan"] = day.isin(set(c2.date[c2.ramadan == 1])).astype(int)
    r = c2[c2.ramadan == 1]
    iftar_bins = set(pd.to_datetime(r.date.dt.strftime("%Y-%m-%d") + " " + r.iftar_local).dt.floor("h"))
    d["iftar"] = t.isin(iftar_bins).astype(int)
    d["pre_iftar"] = t.isin({b - pd.Timedelta(hours=1) for b in iftar_bins}).astype(int)
    with (INTERIM / "curfews.csv").open(encoding="utf-8", newline="") as f:
        cur = [(pd.Timestamp(r["start_local"]), pd.Timestamp(r["end_local"]))
               for r in csv.DictReader(f) if r["scope"] == "genel"]
    d["curfew"] = hourly_flags_from_intervals(t, cur)

    w = pd.read_csv(INTERIM / "weather_hourly.csv", parse_dates=["datetime_local"])
    w = w.rename(columns={"temperature_2m": "temp_c", "precipitation": "precip_mm", "wind_speed_10m": "wind_kmh"})
    w["snow"] = (w.snowfall > 0).astype(int)
    d = d.merge(w[["datetime_local", "stadium_id", "temp_c", "precip_mm", "wind_kmh", "snow"]],
                on=["datetime_local", "stadium_id"], how="left")

    # Maç özellikleri: bu stadyumda (veya ortak hücreli komşusunda) -6..+6 saat içinde maç
    m = load_matches()
    m = m[m.stadium_id.isin(STADIUMS)]
    rows = []
    for r in m.itertuples(index=False):
        k0 = r.kickoff_local.floor("h")
        for sid in {r.stadium_id} | SHARED.get(r.stadium_id, set()):
            for k in REL_RANGE:
                rows.append((sid, k0 + pd.Timedelta(hours=k), k, int(r.is_derby), int(r.fans_allowed),
                             r.kickoff_local.hour, str(r.match_id), int(sid == r.stadium_id)))
    mh = pd.DataFrame(rows, columns=["stadium_id", "datetime_local", "rel_hour", "is_derby", "fans",
                                     "kickoff_hour", "match_id", "own_stadium"])
    # Aynı saate iki maç düşerse (BJK-KAS aynı gün) kendi stadyumundaki maç önceliklidir
    mh["abs_rel"] = mh.rel_hour.abs()
    mh = mh.sort_values(["own_stadium", "abs_rel"], ascending=[False, True])
    mh = mh.drop_duplicates(["stadium_id", "datetime_local"]).drop(columns="abs_rel")
    d = d.merge(mh, on=["stadium_id", "datetime_local"], how="left")
    d["match_here"] = d.rel_hour.notna().astype(int)
    for c in ["is_derby", "fans", "kickoff_hour"]:
        d[c] = d[c].fillna(-1)

    # Stadyumdaki diğer etkinlikler (Avrupa/kupa/milli/hazırlık maçı, konser): events.csv
    ev = pd.read_csv(INTERIM / "events.csv", parse_dates=["start_local", "end_local"])
    d["other_event_here"] = 0
    for s in STADIUMS:
        e = ev[ev.stadium_id.isin({s} | SHARED.get(s, set()))]
        sel = d.stadium_id == s
        d.loc[sel, "other_event_here"] = hourly_flags_from_intervals(
            d.loc[sel, "datetime_local"], list(zip(e.start_local, e.end_local)))
    d = d[d.speed.notna()].reset_index(drop=True)
    return d, m


# ---------------------------------------------------------------------------
# 2) Modeller
# ---------------------------------------------------------------------------
def fit_lgb(train: pd.DataFrame, feats: list[str]) -> lgb.Booster:
    """Eğitimin son %10'u (zamanca) erken durdurma için ayrılır; sonra en iyi tur sayısıyla tüm eğitimde
    yeniden eğitilir. Test verisi hiçbir aşamada görülmez."""
    tr = train.sort_values("datetime_local")
    cut = tr.datetime_local.quantile(0.9)
    a, b = tr[tr.datetime_local < cut], tr[tr.datetime_local >= cut]
    cat = ["stadium"]
    ds_a = lgb.Dataset(a[feats], a.speed, categorical_feature=cat, free_raw_data=False)
    ds_b = lgb.Dataset(b[feats], b.speed, categorical_feature=cat, reference=ds_a)
    bst = lgb.train(LGB_PARAMS, ds_a, N_ROUNDS, valid_sets=[ds_b],
                    callbacks=[lgb.early_stopping(100, verbose=False)])
    n = max(bst.best_iteration, 100)
    return lgb.train(LGB_PARAMS, lgb.Dataset(tr[feats], tr.speed, categorical_feature=cat), n)


def metrics(y, p) -> dict:
    e = np.asarray(p) - np.asarray(y)
    ss = np.sum((y - np.mean(y)) ** 2)
    return dict(n=len(e), MAE=np.mean(np.abs(e)), RMSE=np.sqrt(np.mean(e ** 2)),
                R2=1 - np.sum(e ** 2) / ss if ss > 0 else np.nan, bias=np.mean(e))


def run(d: pd.DataFrame) -> dict:
    preds, models, importances, shap_rows = [], {}, [], []
    for name, t0, t1 in FOLDS:
        train = d[d.datetime_local < t0]
        test = d[(d.datetime_local >= t0) & (d.datetime_local < t1)].copy()
        print(f"  {name}: eğitim {len(train):,} saat, test {len(test):,} saat")
        # B0: tarihsel ortalama
        hist = train.groupby(["stadium_id", "dow", "hour"]).speed.mean().rename("pred_B0_hist")
        test = test.merge(hist, on=["stadium_id", "dow", "hour"], how="left")
        test["pred_B1_lag168"] = test.lag168.fillna(test.pred_B0_hist)
        for tag, feats in [("MLB", BASE_FEATURES), ("MLM", BASE_FEATURES + MATCH_FEATURES)]:
            bst = fit_lgb(train, feats)
            test[f"pred_{tag}"] = bst.predict(test[feats])
            models[(name, tag)] = bst
            gain = bst.feature_importance("gain")
            importances.append(pd.DataFrame({"fold": name, "model": tag, "feature": feats,
                                             "gain_share": gain / gain.sum()}))
            if tag == "MLM":
                contrib = bst.predict(test[feats], pred_contrib=True)
                sv = pd.DataFrame(contrib[:, :-1], columns=feats, index=test.index)
                sv["shap_match_total"] = sv[MATCH_FEATURES].sum(axis=1)
                sv["base_value"] = contrib[:, -1]
                meta = test[["datetime_local", "stadium_id", "match_id", "rel_hour", "fans", "own_stadium"]].rename(
                    columns={"rel_hour": "meta_rel_hour", "fans": "meta_fans"})
                sv = pd.concat([meta, sv], axis=1)
                sv["fold"] = name
                shap_rows.append(sv)
        test["fold"] = name
        preds.append(test)
    return dict(pred=pd.concat(preds, ignore_index=True), imp=pd.concat(importances, ignore_index=True),
                shap=pd.concat(shap_rows, ignore_index=True), models=models)


# ---------------------------------------------------------------------------
# 3) Değerlendirme
# ---------------------------------------------------------------------------
MODELS = {"pred_B0_hist": "B0 tarihsel ortalama", "pred_B1_lag168": "B1 geçen hafta aynı saat",
          "pred_MLB": "LightGBM, maç bilgisi yok", "pred_MLM": "LightGBM + maç bilgisi"}


def subsets(p: pd.DataFrame) -> dict[str, pd.Series]:
    # Değerlendirmede yalnızca maçın KENDİ stadyumu sayılır (BJK-KAS ortak hücrelerinden gelen komşu maç saatleri
    # özellik olarak kullanılır ama "maç saati" alt kümesine girmez; yoksa aynı maç iki stadyumda sayılırdı).
    own = (p.match_here == 1) & (p.own_stadium == 1)
    return {"Tüm saatler": pd.Series(True, index=p.index),
            "Maç penceresi (-3..+3)": own & p.rel_hour.isin(list(WINDOW_REL)),
            "Maç sonrası (+2..+3)": own & p.rel_hour.isin(list(POST_REL)),
            "Maçsız saatler": p.match_here == 0}


def evaluate(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for fold in [None] + [f[0] for f in FOLDS]:
        q = p if fold is None else p[p.fold == fold]
        for sname, sel in subsets(q).items():
            for col, label in MODELS.items():
                r = metrics(q.loc[sel, "speed"], q.loc[sel, col])
                rows.append(dict(fold=fold or "İki kat birlikte", subset=sname, model=label, **r))
    return pd.DataFrame(rows)


def per_match(p: pd.DataFrame, rng_seed: int = SEED, n_boot: int = 5000) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Her test maçı için pencere (-3..+3) MAE'si; ML-B ve ML-M eşleştirilmiş karşılaştırma."""
    w = p[(p.match_here == 1) & (p.own_stadium == 1) & p.rel_hour.isin(list(WINDOW_REL))].copy()
    w["ae_B"] = (w.pred_MLB - w.speed).abs()
    w["ae_M"] = (w.pred_MLM - w.speed).abs()
    pm = (w.groupby(["match_id", "stadium_id", "fold"])
            .agg(n_hours=("speed", "size"), mae_B=("ae_B", "mean"), mae_M=("ae_M", "mean"),
                 fans=("fans", "first"), is_derby=("is_derby", "first")).reset_index())
    pm = pm[pm.n_hours >= 4]
    pm["gain"] = pm.mae_B - pm.mae_M           # pozitif = maç bilgisi hatayı azalttı
    rng = np.random.default_rng(rng_seed)
    rows = []
    for name, g in [("Tümü", pm)] + [(s, pm[pm.stadium_id == s]) for s in STADIUMS]:
        if len(g) < 5:
            continue
        boot = [rng.choice(g.gain.to_numpy(), len(g)).mean() for _ in range(n_boot)]
        st = wilcoxon(g.gain, alternative="greater")
        rows.append(dict(group=name, n_matches=len(g), mae_B=g.mae_B.mean(), mae_M=g.mae_M.mean(),
                         gain_kmh=g.gain.mean(), gain_pct=100 * g.gain.mean() / g.mae_B.mean(),
                         gain_ci_low=np.quantile(boot, 0.025), gain_ci_high=np.quantile(boot, 0.975),
                         share_improved=(g.gain > 0).mean(), wilcoxon_p_one_sided=st.pvalue))
    return pm, pd.DataFrame(rows)


def shap_by_rel(shap: pd.DataFrame) -> pd.DataFrame:
    """Maç özelliklerinin toplam SHAP katkısı (km/s), rel_hour'a göre. Bir tür 'ML olay çalışması'."""
    s = shap[shap.meta_rel_hour.notna() & (shap.own_stadium == 1)].copy()
    s["rel_hour"] = s.meta_rel_hour.astype(int)
    out = []
    for keys, g in [(("ALL",), s)] + [((st,), s[s.stadium_id == st]) for st in STADIUMS]:
        a = g.groupby("rel_hour").agg(shap_match_kmh=("shap_match_total", "mean"), n=("shap_match_total", "size"),
                                      base_kmh=("base_value", "mean")).reset_index()
        a["stadium_id"] = keys[0]
        out.append(a)
    return pd.concat(out, ignore_index=True)


def shap_summary(shap: pd.DataFrame) -> pd.DataFrame:
    feats = BASE_FEATURES + MATCH_FEATURES
    rows = []
    for sname, sel in [("Tüm test saatleri", pd.Series(True, index=shap.index)),
                       ("Maç penceresi (-3..+3)", shap.meta_rel_hour.isin(list(WINDOW_REL)) & (shap.own_stadium == 1))]:
        g = shap.loc[sel, feats].abs().mean()
        for f, v in g.items():
            rows.append(dict(subset=sname, feature=f, mean_abs_shap_kmh=v, is_match_feature=f in MATCH_FEATURES))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-report", action="store_true")
    args = ap.parse_args()
    print("Tablo kuruluyor...")
    d, m = build_table()
    print(f"  {len(d):,} stadyum-saat, maç saati (-6..+6): {int(d.match_here.sum()):,}")
    print("Modeller eğitiliyor (iki kat x iki LightGBM)...")
    out = run(d)
    p = out["pred"]
    ev = evaluate(p)
    pm, pm_sum = per_match(p)
    rel = shap_by_rel(out["shap"])
    ssum = shap_summary(out["shap"])

    show = ev[ev.fold == "İki kat birlikte"].pivot(index="model", columns="subset", values="MAE")
    print("\nMAE (km/s), iki test yılı birlikte:")
    print(show.round(3).to_string())
    print("\nMaç bazında kazanç (ML-B MAE - ML-M MAE), pencere -3..+3:")
    print(pm_sum.round(4).to_string(index=False))

    PROCESSED.mkdir(parents=True, exist_ok=True)
    ev.to_csv(PROCESSED / "ml_metrics.csv", index=False)
    pm.to_csv(PROCESSED / "ml_per_match.csv", index=False)
    pm_sum.to_csv(PROCESSED / "ml_per_match_summary.csv", index=False)
    out["imp"].to_csv(PROCESSED / "ml_importance.csv", index=False)
    rel.to_csv(PROCESSED / "ml_shap_by_rel_hour.csv", index=False)
    ssum.to_csv(PROCESSED / "ml_shap_summary.csv", index=False)
    p[["datetime_local", "stadium_id", "fold", "speed", "match_here", "own_stadium", "rel_hour", "match_id"] + list(MODELS)].to_csv(
        PROCESSED / "ml_predictions.csv", index=False)
    manifest = dict(n_rows=int(len(d)), folds=[[f[0], str(f[1]), str(f[2])] for f in FOLDS],
                    features_base=BASE_FEATURES, features_match=MATCH_FEATURES, params=LGB_PARAMS,
                    rounds={f"{k[0]}|{k[1]}": int(v.current_iteration()) for k, v in out["models"].items()},
                    versions={"python": sys.version.split()[0], "lightgbm": lgb.__version__,
                              "pandas": pd.__version__, "numpy": np.__version__})
    (PROCESSED / "ml_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.no_report:
        return
    from report_ml import make_figures, write_report
    title = make_figures(ev, pm, pm_sum, rel, ssum, p)
    write_report(ev, pm_sum, rel, ssum, out["imp"], manifest, title)
    print("\nBitti. Rapor: reports/ML_RAPORU.md")


if __name__ == "__main__":
    main()
