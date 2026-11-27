"""
ml_compare.py - Farklı makine öğrenmesi yöntemlerinin karşılaştırılması (final aşaması).

Çalıştırma (proje kökünden, .venv aktifken, ÖNCE ml_predict.py çalışmış olmalı):
    python src/ml_compare.py                 # tam çalıştırma (Random Forest 300 ağaç)
    python src/ml_compare.py --rf-trees 50   # hızlı deneme

Neden?
------
Hocanın proje metni finalde "farklı ML yöntemlerinin karşılaştırılmasını" istiyor. ml_predict.py iki basit
kıyas (B0 tarihsel ortalama, B1 geçen hafta aynı saat) ve tek bir öğrenen model ailesi (LightGBM) kullanıyordu.
Bu dosya aynı veri tablosu, aynı özellikler ve aynı yıllara göre ileri doğrulama katlarıyla iki farklı yöntem
ailesi daha ekliyor:

  Ridge          Doğrusal regresyon + L2 cezası (ceza katsayısı alpha). En basit öğrenen model.
  Random Forest  Bagging: birbirinden bağımsız yüzlerce karar ağacının ortalaması.
  LightGBM       Boosting: ağaçlar sırayla, bir öncekinin hatasını düzelterek eklenir (ml_predict.py'den alınır).

Her yöntem iki kez eğitilir: maç bilgisi olmadan (temel özellikler) ve maç bilgisiyle. Böylece iki soru cevaplanır:
  1) Hangi yöntem en iyi tahmin ediyor?
  2) "Maç bilgisi hatayı azaltıyor" sonucu yöntemden bağımsız mı?

Adil karşılaştırma kuralları
----------------------------
- Satırlar, katlar ve test saatleri ml_predict.py ile birebir aynı (build_table, FOLDS, subsets fonksiyonları
  oradan alınır). LightGBM tahminleri ml_predictions.csv'den okunur, yeniden eğitilmez; satır sayısı tutmazsa
  script durur.
- Test yılları hiçbir aşamada kullanılmaz. Ridge'in alpha değeri, LightGBM'in erken durdurmasıyla aynı şekilde
  eğitimin zamanca son %10'unda seçilir, sonra tüm eğitimde yeniden eğitilir.
- Random Forest ayarları sabit (LightGBM gibi ayar araması yok).

Doğrusal modelin özellikleri
----------------------------
Ağaç modelleri etkileşimleri (ör. "Kadıköy'de saat 21") kendileri öğrenir. Doğrusal model öğrenemez; bu yüzden
Ridge için aynı bilgiler elle kodlandı:
  - Stadyum × saat, stadyum × hafta günü ve ay için 0/1 sütunları (one-hot).
  - Sayısal değişkenler (zaman eğilimi, hava, gecikmeli hızlar) eğitimin ortalaması ve standart sapmasıyla
    ölçeklenir; eksik gecikmeli hız eğitimin medyanıyla doldurulur ve ayrıca "eksik" bayrağı eklenir.
  - Maç bilgisi: stadyum × göreli saat (−6..+6), seyirci × göreli saat, derbi × göreli saat, stadyumda başka
    etkinlik. Yani her stadyum ve her maç saati için ayrı bir "maç etkisi" katsayısı.

Çıktılar: data/processed/ml_compare_*.csv, ml_compare_manifest.json, reports/figures/ml_compare.png,
reports/ML_KARSILASTIRMA.md
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import PROCESSED  # noqa: E402
from ml_predict import (BASE_FEATURES, FOLDS, MATCH_FEATURES, POST_REL, SEED, STADIUMS,  # noqa: E402
                        WINDOW_REL, build_table, metrics, subsets)

REL_HOURS = list(range(-6, 7))
NUM_COLS = ["t_years", "temp_c", "precip_mm", "wind_kmh", "lag24", "lag168", "lag_4w_median"]
LAG_COLS = ["lag24", "lag168", "lag_4w_median"]
BIN_COLS = ["is_weekend", "holiday", "arife", "school_holiday", "ramadan", "iftar", "pre_iftar", "curfew", "snow"]
ALPHAS = [0.01, 0.1, 1.0, 10.0, 100.0, 1000.0]
RF_PARAMS = dict(min_samples_leaf=20, max_features=0.5, max_samples=0.5, n_jobs=-1, random_state=SEED)

LEARNERS = {"Ridge": ("pred_RIDGE_B", "pred_RIDGE_M"),
            "Random Forest": ("pred_RF_B", "pred_RF_M"),
            "LightGBM": ("pred_MLB", "pred_MLM")}
MODELS = {"pred_B0_hist": "B0 tarihsel ortalama", "pred_B1_lag168": "B1 geçen hafta aynı saat",
          "pred_RIDGE_B": "Ridge, maç bilgisi yok", "pred_RIDGE_M": "Ridge + maç bilgisi",
          "pred_RF_B": "Random Forest, maç bilgisi yok", "pred_RF_M": "Random Forest + maç bilgisi",
          "pred_MLB": "LightGBM, maç bilgisi yok", "pred_MLM": "LightGBM + maç bilgisi"}


# ---------------------------------------------------------------------------
# 1) Ridge için tasarım matrisi
# ---------------------------------------------------------------------------
def fit_scaling(train: pd.DataFrame) -> dict:
    """Ölçekleme ve eksik doldurma değerleri YALNIZCA eğitim verisinden hesaplanır."""
    med = {c: float(train[c].median()) for c in NUM_COLS}
    filled = pd.DataFrame({c: train[c].fillna(med[c]) for c in NUM_COLS})
    sd = filled.std().replace(0, 1.0)
    return dict(median=med, mean=filled.mean().to_dict(), sd=sd.to_dict())


def ridge_design(df: pd.DataFrame, scale: dict, with_match: bool) -> np.ndarray:
    """Ridge için sayısal matris. Sütun sırası sabit; eğitim ve testte aynı."""
    n = len(df)
    cols = []
    for c in NUM_COLS:
        v = df[c].fillna(scale["median"][c]).to_numpy(float)
        cols.append((v - scale["mean"][c]) / scale["sd"][c])
    for c in LAG_COLS:
        cols.append(df[c].isna().to_numpy(float))
    for c in BIN_COLS:
        cols.append(df[c].to_numpy(float))
    st, hr, dw, mo = (df[c].to_numpy() for c in ("stadium", "hour", "dow", "month"))
    for s in range(len(STADIUMS)):
        for h in range(24):
            cols.append(((st == s) & (hr == h)).astype(float))
        for d in range(7):
            cols.append(((st == s) & (dw == d)).astype(float))
    for m in range(1, 13):
        cols.append((mo == m).astype(float))
    if with_match:
        here = df.match_here.to_numpy() == 1
        rel = df.rel_hour.fillna(-99).to_numpy()
        fans = (df.fans.to_numpy() == 1)
        derby = (df.is_derby.to_numpy() == 1)
        for k in REL_HOURS:
            at_k = here & (rel == k)
            for s in range(len(STADIUMS)):
                cols.append((at_k & (st == s)).astype(float))
            cols.append((at_k & fans).astype(float))
            cols.append((at_k & derby).astype(float))
        cols.append(df.other_event_here.to_numpy(float))
    X = np.column_stack(cols) if cols else np.zeros((n, 0))
    return X


def time_split(train: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Eğitimin zamanca son %10'u doğrulama (ml_predict.fit_lgb ile aynı kural)."""
    tr = train.sort_values("datetime_local")
    cut = tr.datetime_local.quantile(0.9)
    return tr[tr.datetime_local < cut], tr[tr.datetime_local >= cut]


def fit_ridge(train: pd.DataFrame, with_match: bool) -> tuple[Ridge, dict, float, dict]:
    """alpha doğrulama MAE'sine göre seçilir, sonra tüm eğitimde yeniden eğitilir."""
    a, b = time_split(train)
    sc_a = fit_scaling(a)
    Xa, Xb = ridge_design(a, sc_a, with_match), ridge_design(b, sc_a, with_match)
    val = {}
    for alpha in ALPHAS:
        mdl = Ridge(alpha=alpha).fit(Xa, a.speed.to_numpy())
        val[alpha] = float(np.mean(np.abs(mdl.predict(Xb) - b.speed.to_numpy())))
    best = min(val, key=val.get)
    sc = fit_scaling(train)
    mdl = Ridge(alpha=best).fit(ridge_design(train, sc, with_match), train.speed.to_numpy())
    return mdl, sc, best, val


# ---------------------------------------------------------------------------
# 2) Random Forest
# ---------------------------------------------------------------------------
def tree_matrix(df: pd.DataFrame, feats: list[str]) -> np.ndarray:
    """Ağaçlar için eksik değerler sabit bir değerle işaretlenir (ağaç bunu ayrı bir dal olarak ayırabilir)."""
    x = df[feats].copy()
    if "rel_hour" in x:
        x["rel_hour"] = x.rel_hour.fillna(-99)
    for c in LAG_COLS:
        if c in x:
            x[c] = x[c].fillna(-1)
    return x.to_numpy(float)


def fit_rf(train: pd.DataFrame, feats: list[str], n_trees: int) -> RandomForestRegressor:
    return RandomForestRegressor(n_estimators=n_trees, **RF_PARAMS).fit(tree_matrix(train, feats),
                                                                         train.speed.to_numpy())


# ---------------------------------------------------------------------------
# 3) Eğitim ve tahmin
# ---------------------------------------------------------------------------
def run(d: pd.DataFrame, n_trees: int) -> tuple[pd.DataFrame, dict]:
    preds, info = [], {"ridge_alpha": {}, "ridge_val_mae": {}, "fit_seconds": {}}
    for name, t0, t1 in FOLDS:
        train = d[d.datetime_local < t0]
        test = d[(d.datetime_local >= t0) & (d.datetime_local < t1)].copy()
        print(f"  {name}: eğitim {len(train):,} saat, test {len(test):,} saat")
        for tag, with_match in [("B", False), ("M", True)]:
            feats = BASE_FEATURES + (MATCH_FEATURES if with_match else [])
            t = time.perf_counter()
            mdl, sc, alpha, val = fit_ridge(train, with_match)
            test[f"pred_RIDGE_{tag}"] = mdl.predict(ridge_design(test, sc, with_match))
            info["fit_seconds"][f"{name}|RIDGE_{tag}"] = round(time.perf_counter() - t, 1)
            info["ridge_alpha"][f"{name}|RIDGE_{tag}"] = alpha
            info["ridge_val_mae"][f"{name}|RIDGE_{tag}"] = {str(k): round(v, 4) for k, v in val.items()}
            t = time.perf_counter()
            rf = fit_rf(train, feats, n_trees)
            test[f"pred_RF_{tag}"] = rf.predict(tree_matrix(test, feats))
            info["fit_seconds"][f"{name}|RF_{tag}"] = round(time.perf_counter() - t, 1)
            print(f"    {tag}: Ridge alpha={alpha}, süreler (sn) Ridge "
                  f"{info['fit_seconds'][f'{name}|RIDGE_{tag}']}, RF {info['fit_seconds'][f'{name}|RF_{tag}']}")
        test["fold"] = name
        preds.append(test)
    return pd.concat(preds, ignore_index=True), info


def attach_lightgbm(p: pd.DataFrame, path: Path) -> pd.DataFrame:
    """ml_predict.py'nin LightGBM ve kıyas tahminlerini aynı satırlara ekler."""
    if not path.exists():
        sys.exit(f"{path} yok. Önce `python src/ml_predict.py` çalıştırın.")
    lg = pd.read_csv(path, parse_dates=["datetime_local"])
    keep = ["datetime_local", "stadium_id", "pred_B0_hist", "pred_B1_lag168", "pred_MLB", "pred_MLM"]
    out = p.merge(lg[keep], on=["datetime_local", "stadium_id"], how="left", validate="one_to_one")
    miss = int(out.pred_MLM.isna().sum())
    if miss or len(lg) != len(p):
        sys.exit(f"LightGBM tahminleri satırlarla eşleşmedi (eksik {miss}, ml_predictions {len(lg):,}, "
                 f"bu tablo {len(p):,}). ml_predict.py'yi aynı veriyle yeniden çalıştırın.")
    return out


# ---------------------------------------------------------------------------
# 4) Değerlendirme
# ---------------------------------------------------------------------------
def evaluate(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for fold in [None] + [f[0] for f in FOLDS]:
        q = p if fold is None else p[p.fold == fold]
        for sname, sel in subsets(q).items():
            for col, label in MODELS.items():
                r = metrics(q.loc[sel, "speed"].to_numpy(), q.loc[sel, col].to_numpy())
                rows.append(dict(fold=fold or "İki kat birlikte", subset=sname, model=label, **r))
    return pd.DataFrame(rows)


def per_match_mae(p: pd.DataFrame) -> pd.DataFrame:
    """Her test maçı için pencere (-3..+3) MAE'si, her model için. ml_predict.per_match ile aynı kural (≥4 saat)."""
    w = p[(p.match_here == 1) & (p.own_stadium == 1) & p.rel_hour.isin(list(WINDOW_REL))].copy()
    agg = {"n_hours": ("speed", "size")}
    for col in MODELS:
        w[f"ae_{col}"] = (w[col] - w.speed).abs()
        agg[col] = (f"ae_{col}", "mean")
    pm = w.groupby(["match_id", "stadium_id", "fold"]).agg(**agg).reset_index()
    return pm[pm.n_hours >= 4].reset_index(drop=True)


def holm(pvals: list[float]) -> list[float]:
    order = np.argsort(pvals)
    m, out, run_max = len(pvals), [0.0] * len(pvals), 0.0
    for rank, i in enumerate(order):
        run_max = max(run_max, (m - rank) * pvals[i])
        out[i] = min(1.0, run_max)
    return out


def compare(pm: pd.DataFrame, n_boot: int = 5000) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(a) Her yöntemde maç bilgisinin kazancı; (b) maç bilgili yöntemlerin birbirine karşı eşleştirilmiş testi."""
    rng = np.random.default_rng(SEED)

    def boot_ci(x):
        b = [rng.choice(x, len(x)).mean() for _ in range(n_boot)]
        return np.quantile(b, 0.025), np.quantile(b, 0.975)

    gains = []
    for learner, (cb, cm) in LEARNERS.items():
        g = (pm[cb] - pm[cm]).to_numpy()
        lo, hi = boot_ci(g)
        gains.append(dict(learner=learner, n_matches=len(g), mae_without=pm[cb].mean(), mae_with=pm[cm].mean(),
                          gain_kmh=g.mean(), gain_pct=100 * g.mean() / pm[cb].mean(), ci_low=lo, ci_high=hi,
                          share_improved=(g > 0).mean(),
                          wilcoxon_p_one_sided=wilcoxon(g, alternative="greater").pvalue))
    pairs = []
    withm = {k: v[1] for k, v in LEARNERS.items()}
    names = list(withm)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            diff = (pm[withm[a]] - pm[withm[b]]).to_numpy()      # negatif = a daha iyi
            lo, hi = boot_ci(diff)
            pairs.append(dict(model_a=f"{a} + maç bilgisi", model_b=f"{b} + maç bilgisi", n_matches=len(diff),
                              mean_mae_diff=diff.mean(), ci_low=lo, ci_high=hi, share_a_better=(diff < 0).mean(),
                              wilcoxon_p_two_sided=wilcoxon(diff).pvalue))
    pairs = pd.DataFrame(pairs)
    pairs["holm_p"] = holm(pairs.wilcoxon_p_two_sided.tolist())
    return pd.DataFrame(gains), pairs


# ---------------------------------------------------------------------------
# 5) Ana akış
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rf-trees", type=int, default=300, help="Random Forest ağaç sayısı (varsayılan 300)")
    ap.add_argument("--no-report", action="store_true")
    args = ap.parse_args()
    print("Tablo kuruluyor (ml_predict.py ile aynı)...")
    d, _ = build_table()
    print(f"  {len(d):,} stadyum-saat")
    print(f"Ridge ve Random Forest eğitiliyor (iki kat x maç bilgisi yok/var, RF {args.rf_trees} ağaç)...")
    p, info = run(d, args.rf_trees)
    p = attach_lightgbm(p, PROCESSED / "ml_predictions.csv")
    ev = evaluate(p)
    pm = per_match_mae(p)
    gains, pairs = compare(pm)

    show = ev[ev.fold == "İki kat birlikte"].pivot(index="model", columns="subset", values="MAE")
    print("\nMAE (km/s), iki test yılı birlikte:")
    print(show.reindex(list(MODELS.values())).round(3).to_string())
    print("\nMaç bilgisinin kazancı, yönteme göre (pencere -3..+3, maç başına):")
    print(gains.round(4).to_string(index=False))
    print("\nMaç bilgili yöntemlerin karşılaştırması (negatif fark = ilk model daha iyi):")
    print(pairs.round(4).to_string(index=False))

    PROCESSED.mkdir(parents=True, exist_ok=True)
    ev.to_csv(PROCESSED / "ml_compare_metrics.csv", index=False)
    pm.to_csv(PROCESSED / "ml_compare_per_match.csv", index=False)
    gains.to_csv(PROCESSED / "ml_compare_gain_by_learner.csv", index=False)
    pairs.to_csv(PROCESSED / "ml_compare_pairwise.csv", index=False)
    import sklearn
    manifest = dict(n_rows=int(len(d)), folds=[[f[0], str(f[1]), str(f[2])] for f in FOLDS],
                    ridge_alphas_grid=ALPHAS, rf_params={**RF_PARAMS, "n_estimators": args.rf_trees},
                    n_ridge_features={"B": int(ridge_design(d.head(2), fit_scaling(d), False).shape[1]),
                                      "M": int(ridge_design(d.head(2), fit_scaling(d), True).shape[1])},
                    **info, versions={"python": sys.version.split()[0], "scikit-learn": sklearn.__version__,
                                      "pandas": pd.__version__, "numpy": np.__version__})
    (PROCESSED / "ml_compare_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                                                        encoding="utf-8")
    if args.no_report:
        return
    from report_ml_compare import make_figure, write_report
    make_figure(ev)
    write_report(ev, gains, pairs, manifest)
    print("\nBitti. Rapor: reports/ML_KARSILASTIRMA.md")


if __name__ == "__main__":
    main()
