"""
ml_classify.py - Anormal yavaşlama sınıflandırması + tahmin hatası analizi (final aşaması).

Çalıştırma (proje kökünden, .venv aktifken, ÖNCE ml_predict.py çalışmış olmalı):
    python src/ml_classify.py                  # tam çalıştırma
    python src/ml_classify.py --rf-trees 50    # hızlı deneme
    python src/ml_classify.py --threshold 0.20 # farklı eşik (duyarlılık)

Neden?
------
Hocanın proje metni hedef olarak "average speed, traffic-intensity level, congestion category, or an abnormal
traffic event" sayıyor ve değerlendirmede "primary metric; secondary metrics (calibration, confusion matrix)" ile
"error analysis" istiyor. ml_predict.py / ml_compare.py hızı (sürekli sayı) tahmin ediyordu. Bu dosya:

  A) Aynı veriyle bir SINIFLANDIRMA problemi kuruyor: "Bu stadyumda bu saatte anormal yavaşlama olacak mı?"
  B) Hız tahmin modelinin (LightGBM + maç bilgisi) hangi maçlarda ve hangi koşullarda yanıldığını inceliyor.

A) Hedef: anormal yavaşlama
---------------------------
    anormal = 1  eğer  hız < (1 − eşik) × (son 4 haftada aynı saatin medyanı)        eşik varsayılan 0,15

"Son 4 haftada aynı saatin medyanı" (lag_4w_median) tahmin anında bilinen bir değerdir, yani hedef gelecekten
bilgi kullanmıyor. Bu tanım, kontrol günü fikrinin (aynı saat, yakın haftalar) tahmin tarafındaki karşılığı.

Modeller (hepsi ml_predict.py ile aynı satırlar ve aynı iki kat; her biri maç bilgisi olmadan ve maç bilgisiyle):
  Sabit oran       Her saate eğitimdeki anormal oranını verir (PR-AUC'nin alt sınırı).
  Kural            Kendi stadyumunda maç varsa ve saat +2 ya da +3 ise "anormal" der (maç bilgisi kullanan basit kural).
  Lojistik regresyon   ml_compare.py'deki Ridge sütunlarıyla (doğrusal model). C cezası doğrulamada seçilir.
  Random Forest    ml_compare.py ile aynı ayarlar.
  LightGBM         ml_predict.py ile aynı ayarlar, amaç fonksiyonu ikili (binary).

Eşik ve ayar seçimi: eğitimin zamanca son %10'u doğrulama. Model ilk %90'la eğitilir; doğrulamada (a) lojistik
için C, LightGBM için ağaç sayısı ve (b) F1'i en yüksek yapan olasılık eşiği seçilir. Sonra model tüm eğitimle
yeniden eğitilir ve seçilen eşik test yılına uygulanır. Test yılı hiçbir seçimde kullanılmaz.

Ölçüler: PR-AUC (ortalama kesinlik; dengesiz sınıflarda ana ölçü), ROC-AUC, Brier skoru, seçilen eşikte
kesinlik (precision), duyarlılık (recall), F1 ve karmaşıklık matrisi. Kalibrasyon eğrisi (güvenilirlik grafiği).

B) Hata analizi
---------------
ml_predictions.csv'deki LightGBM + maç bilgisi tahminleri: her test maçının pencere (−3..+3) MAE'si ve işaretli
hatası (tahmin − gerçek; pozitif = model hızı olduğundan yüksek tahmin etti, yani yavaşlamayı kaçırdı).
Gruplar: stadyum, derbi, başlama saati bandı, hafta sonu, pencerede yağış, sezon. En kötü 10 maç listelenir.

Çıktılar: data/processed/ml_class_*.csv, ml_error_*.csv, ml_class_manifest.json,
reports/figures/ml_class_*.png, ml_error_groups.png, reports/ML_SINIFLANDIRMA.md
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import kruskal
from sklearn.calibration import calibration_curve
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix, precision_recall_curve,
                             roc_auc_score)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import PROCESSED, ROOT, load_matches  # noqa: E402
from ml_compare import RF_PARAMS, fit_scaling, ridge_design, time_split, tree_matrix  # noqa: E402
from ml_predict import (BASE_FEATURES, FOLDS, LGB_PARAMS, MATCH_FEATURES, N_ROUNDS, SEED, STADIUMS,  # noqa: E402
                        WINDOW_REL, build_table)
from report_extensions import pfmt, tr  # noqa: E402
from report_model_h1 import BLUE, GRID, INK, INK2, ORANGE, ST_NAME, save, style  # noqa: E402

REPORTS = ROOT / "reports"
C_GRID = [0.1, 1.0, 10.0]
LGB_CLS = {**LGB_PARAMS, "objective": "binary", "metric": "average_precision"}
LEARNERS = ["Lojistik regresyon", "Random Forest", "LightGBM"]
SUBSETS = {"Tüm saatler": "all", "Maç penceresi (-3..+3)": "win"}
GREEN = "#3a9a5b"


# ---------------------------------------------------------------------------
# A1) Hedef ve yardımcılar
# ---------------------------------------------------------------------------
def make_target(d: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Referans (son 4 hafta medyanı) olmayan saatler çıkarılır; hedef 0/1."""
    d = d[d.lag_4w_median.notna() & (d.lag_4w_median > 0)].copy()
    d["y"] = (d.speed < (1 - threshold) * d.lag_4w_median).astype(int)
    return d.reset_index(drop=True)


def best_f1_threshold(y: np.ndarray, p: np.ndarray) -> float:
    """Doğrulama verisinde F1'i en yüksek yapan olasılık eşiği."""
    prec, rec, thr = precision_recall_curve(y, p)
    f1 = 2 * prec[:-1] * rec[:-1] / np.clip(prec[:-1] + rec[:-1], 1e-12, None)
    return float(thr[int(np.nanargmax(f1))]) if len(thr) else 0.5


def window_mask(df: pd.DataFrame) -> np.ndarray:
    return ((df.match_here == 1) & (df.own_stadium == 1) & df.rel_hour.isin(list(WINDOW_REL))).to_numpy()


# ---------------------------------------------------------------------------
# A2) Modeller: her biri (ilk %90'la eğit -> doğrulamada seç -> tümüyle yeniden eğit) döndürür
# ---------------------------------------------------------------------------
def fit_logit(train: pd.DataFrame, with_match: bool):
    a, b = time_split(train)
    sc_a = fit_scaling(a)
    Xa, Xb = ridge_design(a, sc_a, with_match), ridge_design(b, sc_a, with_match)
    best, best_ap, best_pb = None, -1, None
    for c in C_GRID:
        m = LogisticRegression(C=c, max_iter=3000).fit(Xa, a.y)
        pb = m.predict_proba(Xb)[:, 1]
        ap = average_precision_score(b.y, pb)
        if ap > best_ap:
            best, best_ap, best_pb = c, ap, pb
    thr = best_f1_threshold(b.y.to_numpy(), best_pb)
    sc = fit_scaling(train)
    m = LogisticRegression(C=best, max_iter=3000).fit(ridge_design(train, sc, with_match), train.y)
    return (lambda df: m.predict_proba(ridge_design(df, sc, with_match))[:, 1]), thr, {"C": best}


def fit_rf_cls(train: pd.DataFrame, feats: list[str], n_trees: int):
    a, b = time_split(train)
    m = RandomForestClassifier(n_estimators=n_trees, **RF_PARAMS).fit(tree_matrix(a, feats), a.y)
    thr = best_f1_threshold(b.y.to_numpy(), m.predict_proba(tree_matrix(b, feats))[:, 1])
    m = RandomForestClassifier(n_estimators=n_trees, **RF_PARAMS).fit(tree_matrix(train, feats), train.y)
    return (lambda df: m.predict_proba(tree_matrix(df, feats))[:, 1]), thr, {}


def fit_lgb_cls(train: pd.DataFrame, feats: list[str]):
    a, b = time_split(train)
    ds_a = lgb.Dataset(a[feats], a.y, categorical_feature=["stadium"], free_raw_data=False)
    ds_b = lgb.Dataset(b[feats], b.y, categorical_feature=["stadium"], reference=ds_a)
    bst = lgb.train(LGB_CLS, ds_a, N_ROUNDS, valid_sets=[ds_b], callbacks=[lgb.early_stopping(100, verbose=False)])
    n = max(bst.best_iteration, 100)
    thr = best_f1_threshold(b.y.to_numpy(), bst.predict(b[feats], num_iteration=n))
    full = lgb.train(LGB_CLS, lgb.Dataset(train[feats], train.y, categorical_feature=["stadium"]), n)
    return (lambda df: full.predict(df[feats])), thr, {"rounds": int(n)}


def run(d: pd.DataFrame, n_trees: int) -> tuple[pd.DataFrame, dict]:
    preds, info = [], {"thresholds": {}, "params": {}, "fit_seconds": {}}
    for name, t0, t1 in FOLDS:
        train = d[d.datetime_local < t0]
        test = d[(d.datetime_local >= t0) & (d.datetime_local < t1)].copy()
        print(f"  {name}: eğitim {len(train):,} saat (anormal %{100 * train.y.mean():.1f}), test {len(test):,}")
        rate = train.y.mean()
        test["p_Sabit oran"] = rate
        info["thresholds"][f"{name}|Sabit oran"] = 0.5          # hiçbir saati 'anormal' demez
        test["p_Kural"] = window_mask(test) & test.rel_hour.isin([2, 3]).to_numpy()
        test["p_Kural"] = test["p_Kural"].astype(float)
        info["thresholds"][f"{name}|Kural"] = 0.5
        for tag, with_match in [("yok", False), ("maç", True)]:
            feats = BASE_FEATURES + (MATCH_FEATURES if with_match else [])
            for learner, fitter in [("Lojistik regresyon", lambda: fit_logit(train, with_match)),
                                    ("Random Forest", lambda: fit_rf_cls(train, feats, n_trees)),
                                    ("LightGBM", lambda: fit_lgb_cls(train, feats))]:
                key = f"{learner} | {tag}"
                t = time.perf_counter()
                predict, thr, par = fitter()
                test[f"p_{key}"] = predict(test)
                info["thresholds"][f"{name}|{key}"] = thr
                info["params"][f"{name}|{key}"] = par
                info["fit_seconds"][f"{name}|{key}"] = round(time.perf_counter() - t, 1)
                print(f"    {key}: eşik {thr:.3f} {par} ({info['fit_seconds'][f'{name}|{key}']} sn)")
        test["fold"] = name
        preds.append(test)
    return pd.concat(preds, ignore_index=True), info


def model_keys() -> list[str]:
    return ["Sabit oran", "Kural"] + [f"{l} | {t}" for l in LEARNERS for t in ("yok", "maç")]


# ---------------------------------------------------------------------------
# A3) Değerlendirme
# ---------------------------------------------------------------------------
def classify_metrics(p: pd.DataFrame, info: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, cms = [], []
    yhat = {}
    for k in model_keys():
        thr = p.fold.map({f[0]: info["thresholds"][f"{f[0]}|{k}"] for f in FOLDS}).to_numpy()
        yhat[k] = (p[f"p_{k}"].to_numpy() >= thr).astype(int) if k != "Sabit oran" else np.zeros(len(p), int)
    masks = {"Tüm saatler": np.ones(len(p), bool), "Maç penceresi (-3..+3)": window_mask(p)}
    for sname, msk in masks.items():
        y = p.y.to_numpy()[msk]
        for k in model_keys():
            s, yh = p[f"p_{k}"].to_numpy()[msk], yhat[k][msk]
            tn, fp, fn, tp = confusion_matrix(y, yh, labels=[0, 1]).ravel()
            prec = tp / (tp + fp) if tp + fp else np.nan
            rec = tp / (tp + fn) if tp + fn else np.nan
            const = k == "Sabit oran"      # sabit skor: PR-AUC = anormal oranı, ROC-AUC = 0,5 (tanım gereği)
            rows.append(dict(subset=sname, model=k, n=int(msk.sum()), prevalence=y.mean(),
                             pr_auc=y.mean() if const else (average_precision_score(y, s) if y.any() else np.nan),
                             roc_auc=0.5 if const else (roc_auc_score(y, s) if 0 < y.mean() < 1 else np.nan),
                             brier=brier_score_loss(y, np.clip(s, 0, 1)), precision=prec, recall=rec,
                             f1=2 * prec * rec / (prec + rec) if prec and rec and prec + rec else np.nan))
            cms.append(dict(subset=sname, model=k, tn=int(tn), fp=int(fp), fn=int(fn), tp=int(tp)))
    return pd.DataFrame(rows), pd.DataFrame(cms)


def calibration(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for k in [f"{l} | maç" for l in LEARNERS]:
        frac, mean = calibration_curve(p.y, np.clip(p[f"p_{k}"], 0, 1), n_bins=10, strategy="uniform")
        rows += [dict(model=k, bin=i, mean_predicted=m, observed_rate=f) for i, (m, f) in enumerate(zip(mean, frac))]
    return pd.DataFrame(rows)


def pr_curves(p: pd.DataFrame) -> pd.DataFrame:
    msk = window_mask(p)
    rows = []
    for k in [f"{l} | {t}" for l in LEARNERS for t in ("yok", "maç")]:
        prec, rec, _ = precision_recall_curve(p.y[msk], p[f"p_{k}"][msk])
        idx = np.linspace(0, len(prec) - 1, min(len(prec), 200)).astype(int)
        rows += [dict(model=k, precision=prec[i], recall=rec[i]) for i in idx]
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# B) Hata analizi (hız tahmini, LightGBM + maç bilgisi)
# ---------------------------------------------------------------------------
def error_analysis(d: pd.DataFrame, pred_path: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if not pred_path.exists():
        sys.exit(f"{pred_path} yok. Önce `python src/ml_predict.py` çalıştırın.")
    lg = pd.read_csv(pred_path, parse_dates=["datetime_local"], dtype={"match_id": str})
    w = lg[(lg.match_here == 1) & (lg.own_stadium == 1) & lg.rel_hour.isin(list(WINDOW_REL))].copy()
    w = w.merge(d[["datetime_local", "stadium_id", "precip_mm"]], on=["datetime_local", "stadium_id"], how="left")
    w["err"] = w.pred_MLM - w.speed
    pm = (w.groupby(["match_id", "stadium_id", "fold"])
            .agg(n_hours=("speed", "size"), mae=("err", lambda e: e.abs().mean()), bias=("err", "mean"),
                 rain_mm=("precip_mm", "sum")).reset_index())
    pm = pm[pm.n_hours >= 4]
    m = load_matches()[["match_id", "season", "kickoff_local", "home_team", "away_team", "is_derby"]]
    m["match_id"] = m.match_id.astype(str)
    pm = pm.merge(m, on="match_id", how="left")
    h = pm.kickoff_local.dt.hour
    pm["kickoff_band"] = np.select([h < 17, h < 20], ["<17:00", "17:00-19:59"], "20:00+")
    pm["weekend"] = np.where(pm.kickoff_local.dt.day_of_week >= 5, "Hafta sonu", "Hafta içi")
    pm["rain"] = np.where(pm.rain_mm > 0.5, "Yağışlı (>0,5 mm)", "Kuru")
    pm["derby"] = np.where(pm.is_derby == 1, "Derbi", "Derbi değil")
    pm["stadium"] = pm.stadium_id.map(ST_NAME)
    rows = []
    for gname, col in [("Stadyum", "stadium"), ("Derbi", "derby"), ("Başlama saati", "kickoff_band"),
                       ("Gün", "weekend"), ("Yağış", "rain"), ("Sezon", "season")]:
        groups = [g.mae.to_numpy() for _, g in pm.groupby(col) if len(g) >= 3]
        kw_p = kruskal(*groups).pvalue if len(groups) > 1 else np.nan
        for level, g in pm.groupby(col):
            rows.append(dict(group=gname, level=level, n_matches=len(g), mae=g.mae.mean(), median_mae=g.mae.median(),
                             bias=g.bias.mean(), share_underpredicted_slowdown=(g.bias > 0).mean(),
                             kruskal_p=kw_p))
    worst = pm.sort_values("mae", ascending=False).head(10)
    return pm, pd.DataFrame(rows), worst


# ---------------------------------------------------------------------------
# Şekiller ve rapor
# ---------------------------------------------------------------------------
def make_figures(met, cms, cal, prc, grp) -> None:
    style()
    # PR eğrileri, maç penceresi
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    colors = {"Lojistik regresyon": GREEN, "Random Forest": BLUE, "LightGBM": ORANGE}
    for k, g in prc.groupby("model", sort=False):
        l, t = k.split(" | ")
        ax.plot(g.recall, g.precision, color=colors[l], lw=2 if t == "maç" else 1.2,
                ls="-" if t == "maç" else "--", label=f"{l}, maç bilgisi {'var' if t == 'maç' else 'yok'}")
    prev = met[(met.subset == "Maç penceresi (-3..+3)") & (met.model == "Sabit oran")].prevalence.iloc[0]
    ax.axhline(prev, color=INK2, lw=1, ls=":")
    ax.text(1, prev, " anormal oranı", va="bottom", ha="right", fontsize=8, color=INK2)
    ax.set_xlabel("Duyarlılık (recall)")
    ax.set_ylabel("Kesinlik (precision)")
    ax.set_title("Maç saatlerinde anormal yavaşlama: PR eğrileri", color=INK, fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=7.5, loc="upper right")
    ax.grid(color=GRID, lw=.6)
    save(fig, "ml_class_pr")
    # Kalibrasyon
    fig, ax = plt.subplots(figsize=(5, 4.2))
    ax.plot([0, 1], [0, 1], color=INK2, lw=1, ls="--")
    for k, g in cal.groupby("model", sort=False):
        ax.plot(g.mean_predicted, g.observed_rate, marker="o", ms=4, lw=1.8, color=colors[k.split(" | ")[0]],
                label=k.split(" | ")[0])
    ax.set_xlabel("Modelin verdiği olasılık")
    ax.set_ylabel("Gerçekleşen anormal oranı")
    ax.set_title("Kalibrasyon (maç bilgili modeller, tüm test saatleri)", color=INK, fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(color=GRID, lw=.6)
    save(fig, "ml_class_calibration")
    # Karmaşıklık matrisleri, en iyi maç bilgili model
    best = met[(met.subset == "Maç penceresi (-3..+3)") & met.model.str.endswith("| maç")].sort_values(
        "pr_auc", ascending=False).model.iloc[0]
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), gridspec_kw={"wspace": 0.15})
    for ax, s in zip(axes, ["Tüm saatler", "Maç penceresi (-3..+3)"]):
        c = cms[(cms.subset == s) & (cms.model == best)].iloc[0]
        mat = np.array([[c.tn, c.fp], [c.fn, c.tp]])
        ax.imshow(mat / mat.sum(axis=1, keepdims=True), cmap="Blues", vmin=0, vmax=1)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{mat[i, j]:,}".replace(",", "."), ha="center", va="center", fontsize=10,
                        color="white" if mat[i, j] / mat[i].sum() > .5 else INK)
        ax.set_xticks([0, 1], ["Tahmin: normal", "Tahmin: anormal"])
        ax.set_yticks([0, 1], ["Gerçek: normal", "Gerçek: anormal"] if ax is axes[0] else ["", ""])
        ax.set_title(s, color=INK, fontsize=10, loc="left")
    fig.suptitle(f"Karmaşıklık matrisi: {best.replace(' | maç', ' + maç bilgisi')}", x=.01, ha="left",
                 color=INK, fontsize=11)
    save(fig, "ml_class_confusion")
    # Hata analizi
    g = grp[grp.group.isin(["Stadyum", "Derbi", "Başlama saati", "Yağış"])]
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    y = np.arange(len(g))[::-1]
    ax.barh(y, g.mae, color=[ORANGE if gr == "Stadyum" else BLUE for gr in g.group], height=.6)
    ax.set_yticks(y, [f"{a}: {b} (n={n})" for a, b, n in zip(g.group, g.level, g.n_matches)], fontsize=8)
    for yy, v in zip(y, g.mae):
        ax.text(v, yy, f" {tr(v, 2)}", va="center", fontsize=8, color=INK)
    ax.set_xlabel("Maç penceresi MAE (km/s), LightGBM + maç bilgisi")
    ax.set_title("Model hangi maçlarda daha çok yanılıyor?", color=INK, fontsize=10, loc="left")
    ax.grid(axis="x", color=GRID, lw=.6)
    save(fig, "ml_error_groups")


def write_report(met, cms, grp, worst, manifest) -> None:
    L = []
    add = L.append
    win = "Maç penceresi (-3..+3)"
    mw = met[met.subset == win].set_index("model")
    ma = met[met.subset == "Tüm saatler"].set_index("model")
    learners_m = [f"{l} | maç" for l in LEARNERS]
    best = max(learners_m, key=lambda k: mw.loc[k].pr_auc)
    nice = lambda k: k.replace(" | maç", " + maç bilgisi").replace(" | yok", ", maç bilgisi yok")  # noqa: E731
    thr = manifest["threshold"]

    add("# Anormal yavaşlama sınıflandırması ve hata analizi\n")
    add("Bu dosya `python src/ml_classify.py` ile otomatik üretilir.\n")
    add("## 1. Kısa özet\n")
    add(f"- Hedef: bir stadyum-saatte hız, son 4 haftada aynı saatin medyanından %{int(100 * thr)}'ten fazla düşükse "
        f"'anormal yavaşlama'. Test yıllarında anormal oranı tüm saatlerde %{tr(100 * ma.loc['Sabit oran'].prevalence)}, "
        f"maç saatlerinde (-3..+3) %{tr(100 * mw.loc['Sabit oran'].prevalence)}. Sınıflar dengesiz olduğu için ana ölçü PR-AUC.")
    add(f"- Maç saatlerinde en iyi model **{nice(best)}**: PR-AUC {tr(mw.loc[best].pr_auc, 3)} "
        f"(maç bilgisi olmadan {tr(mw.loc[best.replace('maç', 'yok')].pr_auc, 3)}; rastgele tahminin değeri "
        f"{tr(mw.loc['Sabit oran'].prevalence, 3)}). F1 {tr(mw.loc[best].f1, 2)}, kesinlik {tr(mw.loc[best].precision, 2)}, "
        f"duyarlılık {tr(mw.loc[best].recall, 2)}.")
    gains = [f"{l} {tr(mw.loc[l + ' | yok'].pr_auc, 3)} → {tr(mw.loc[l + ' | maç'].pr_auc, 3)}" for l in LEARNERS]
    up = all(mw.loc[l + " | maç"].pr_auc > mw.loc[l + " | yok"].pr_auc for l in LEARNERS)
    add(("- Maç bilgisi üç yöntemde de maç saatlerindeki PR-AUC'yi artırıyor: " if up else
         "- Maç saatlerinde PR-AUC, maç bilgisi yok → var (her yöntemde aynı yönde değil): ") + "; ".join(gains) + ".")
    add(f"- Basit kural ('kendi stadyumunda maç varsa +2 ve +3 saat anormaldir'): maç saatlerinde F1 "
        f"{tr(mw.loc['Kural'].f1, 2)}, kesinlik {tr(mw.loc['Kural'].precision, 2)}, duyarlılık {tr(mw.loc['Kural'].recall, 2)}.")
    st = grp[grp.group == "Stadyum"].sort_values("mae", ascending=False)
    add(f"- Hata analizi: hız tahmin modeli en çok **{st.iloc[0].level}** maçlarında yanılıyor (maç penceresi MAE "
        f"{tr(st.iloc[0].mae, 2)} km/s), en az **{st.iloc[-1].level}** maçlarında ({tr(st.iloc[-1].mae, 2)} km/s). "
        "Ayrıntılar bölüm 5'te.\n")

    add("## 2. Kurulum\n")
    add(f"- Satırlar ve katlar `ml_predict.py` ile aynı; referansı (son 4 hafta medyanı) olmayan saatler çıkarıldı "
        f"({manifest['n_rows']:,} stadyum-saat).".replace(",", "."))
    add("- Seçimler eğitimin zamanca son %10'unda yapıldı: lojistik regresyonda C ∈ {0,1; 1; 10} (PR-AUC'ye göre), "
        "LightGBM'de ağaç sayısı (erken durdurma), her modelde F1'i en yüksek yapan olasılık eşiği. Sonra model tüm "
        "eğitimle yeniden eğitildi. Test yılı hiçbir seçimde kullanılmadı.")
    add("- Sınıf ağırlığı kullanılmadı: olasılıkların kalibre kalması için. Dengesizlik eşik seçimiyle ele alındı.\n")

    add("## 3. Sonuç tabloları\n")
    for sname in ["Tüm saatler", win]:
        q = met[met.subset == sname].set_index("model")
        add(f"### {sname} (n = {int(q.n.iloc[0]):,}, anormal oranı %{tr(100 * q.prevalence.iloc[0])})\n".replace(",", ".", 1))
        add("| Model | PR-AUC | ROC-AUC | Brier | Kesinlik | Duyarlılık | F1 |")
        add("|---|---|---|---|---|---|---|")
        for k in model_keys():
            r = q.loc[k]
            add(f"| {nice(k)} | {tr(r.pr_auc, 3)} | {tr(r.roc_auc, 3)} | {tr(r.brier, 4)} | {tr(r.precision, 2)} | "
                f"{tr(r.recall, 2)} | {tr(r.f1, 2)} |")
        add("")
    add("'Sabit oran' her saate aynı olasılığı verir: PR-AUC'si anormal oranına eşittir (taban çizgisi), ROC-AUC 0,5 "
        "ve hiçbir saati 'anormal' demediği için kesinlik/duyarlılık tanımsızdır.\n")
    add("![PR eğrileri](figures/ml_class_pr.png)\n")

    add("## 4. Karmaşıklık matrisi ve kalibrasyon\n")
    add("| Alt küme | Model | Doğru normal (TN) | Yanlış alarm (FP) | Kaçırılan (FN) | Yakalanan (TP) |")
    add("|---|---|---|---|---|---|")
    for sname in ["Tüm saatler", win]:
        for k in learners_m:
            c = cms[(cms.subset == sname) & (cms.model == k)].iloc[0]
            add(f"| {sname} | {nice(k)} | {c.tn:,} | {c.fp:,} | {c.fn:,} | {c.tp:,} |".replace(",", "."))
    add("\n![Karmaşıklık matrisi](figures/ml_class_confusion.png)\n")
    add("![Kalibrasyon](figures/ml_class_calibration.png)\n")
    add("- Kalibrasyon: model '%30 olasılık' dediğinde gerçekten saatlerin yaklaşık %30'u anormal mi? Çizgi köşegene ne "
        "kadar yakınsa olasılıklar o kadar güvenilir. Brier skoru bunun sayısal özeti (düşük = iyi).\n")

    add("## 5. Hata analizi: hız tahmini hangi maçlarda yanılıyor?\n")
    add("LightGBM + maç bilgisi (`ml_predict.py`), test maçlarının pencere (-3..+3) MAE'si. İşaretli hata = tahmin − "
        "gerçek; pozitif = model hızı yüksek tahmin etti, yani yavaşlamanın bir kısmını kaçırdı. p: gruplar arasında "
        "MAE farkı için Kruskal-Wallis testi (keşifsel).\n")
    add("| Grup | Düzey | Maç | Ortalama MAE | Medyan MAE | Ortalama işaretli hata | Yavaşlamayı eksik tahmin edilen maç | p |")
    add("|---|---|---|---|---|---|---|---|")
    for r in grp.itertuples(index=False):
        add(f"| {r.group} | {r.level} | {r.n_matches} | {tr(r.mae, 2)} | {tr(r.median_mae, 2)} | {tr(r.bias, 2)} | "
            f"%{tr(100 * r.share_underpredicted_slowdown, 0)} | {pfmt(r.kruskal_p)} |")
    add("\n![Hata grupları](figures/ml_error_groups.png)\n")
    add("**En çok yanılınan 10 maç**\n")
    add("| Tarih | Maç | Stadyum | MAE (km/s) | İşaretli hata |")
    add("|---|---|---|---|---|")
    for r in worst.itertuples(index=False):
        teams = f"{str(r.home_team).split(' A.Ş.')[0].title()} – {str(r.away_team).split(' A.Ş.')[0].title()}"
        add(f"| {r.kickoff_local:%d.%m.%Y %H:%M} | {teams} | {r.stadium} | {tr(r.mae, 2)} | {tr(r.bias, 2)} |")
    add("\n- Bu maçlarda olağandışı bir şey (kaza, yol çalışması, güvenlik önlemi, maç sonrası kutlama) olup olmadığı "
        "haber arşivinden kontrol edilebilir. Model bu tür bilgileri görmüyor.\n")

    add("## 6. Sınırlılıklar\n")
    add(f"- 'Anormal' tanımı bir eşiğe bağlı (%{int(100 * thr)}). `--threshold` ile farklı eşik denenebilir.")
    add("- Referans (son 4 hafta medyanı) geçmiş haftalardaki maçları da içerebilir; medyan bunu büyük ölçüde törpüler.")
    add("- Hava verisi gerçekleşen değer; gerçek bir uyarı sisteminde hava tahmini kullanılırdı.")
    add("- Hata analizi keşifseldir; gruplar birbirinden bağımsız değil (ör. derbiler çoğunlukla FB ve GS'de).\n")
    add("## 7. Yeniden üretim\n")
    add("```powershell\n.\\.venv\\Scripts\\python.exe src/ml_predict.py\n.\\.venv\\Scripts\\python.exe src/ml_classify.py\n```\n")
    add(f"Seçilen eşikler: {json.dumps({k: round(v, 3) for k, v in manifest['thresholds'].items()}, ensure_ascii=False)}. "
        f"Seçilen ayarlar: {json.dumps(manifest['params'], ensure_ascii=False)}. Sürümler: "
        f"{json.dumps(manifest['versions'], ensure_ascii=False)}.")
    (REPORTS / "ML_SINIFLANDIRMA.md").write_text("\n".join(L), encoding="utf-8")


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--threshold", type=float, default=0.15, help="anormal eşiği (varsayılan 0.15 = %%15)")
    ap.add_argument("--rf-trees", type=int, default=300)
    ap.add_argument("--no-report", action="store_true")
    args = ap.parse_args()
    print("Tablo kuruluyor (ml_predict.py ile aynı)...")
    d0, _ = build_table()
    d = make_target(d0, args.threshold)
    print(f"  {len(d):,} stadyum-saat, anormal oranı %{100 * d.y.mean():.2f} (eşik %{100 * args.threshold:.0f})")
    print("Sınıflandırıcılar eğitiliyor...")
    p, info = run(d, args.rf_trees)
    met, cms = classify_metrics(p, info)
    cal, prc = calibration(p), pr_curves(p)
    print("\nMaç penceresi (-3..+3):")
    print(met[met.subset == "Maç penceresi (-3..+3)"][["model", "pr_auc", "roc_auc", "precision", "recall", "f1"]]
          .round(3).to_string(index=False))
    print("Hata analizi (LightGBM + maç bilgisi hız tahmini)...")
    pm, grp, worst = error_analysis(d0, PROCESSED / "ml_predictions.csv")
    print(grp[grp.group == "Stadyum"][["level", "n_matches", "mae", "bias"]].round(2).to_string(index=False))

    PROCESSED.mkdir(parents=True, exist_ok=True)
    met.to_csv(PROCESSED / "ml_class_metrics.csv", index=False)
    cms.to_csv(PROCESSED / "ml_class_confusion.csv", index=False)
    cal.to_csv(PROCESSED / "ml_class_calibration.csv", index=False)
    prc.to_csv(PROCESSED / "ml_class_pr_curves.csv", index=False)
    pm.to_csv(PROCESSED / "ml_error_per_match.csv", index=False)
    grp.to_csv(PROCESSED / "ml_error_groups.csv", index=False)
    import sklearn
    manifest = dict(n_rows=int(len(d)), threshold=args.threshold, rf_trees=args.rf_trees, **info,
                    versions={"python": sys.version.split()[0], "scikit-learn": sklearn.__version__,
                              "lightgbm": lgb.__version__, "pandas": pd.__version__})
    (PROCESSED / "ml_class_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                                                      encoding="utf-8")
    if args.no_report:
        return
    make_figures(met, cms, cal, prc, grp)
    write_report(met, cms, grp, worst, manifest)
    print("\nBitti. Rapor: reports/ML_SINIFLANDIRMA.md")


if __name__ == "__main__":
    main()
