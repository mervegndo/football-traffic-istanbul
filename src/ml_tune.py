"""
ml_tune.py - LightGBM için zaman sıralı ayar (hiperparametre) araması (final aşaması).

Çalıştırma (proje kökünden, .venv aktifken, ÖNCE ml_predict.py çalışmış olmalı):
    python src/ml_tune.py               # 12 aday ayar (yaklaşık 10-20 dakika)
    python src/ml_tune.py --n-configs 4 # hızlı deneme

Neden?
------
Hocanın rapor yönergesi Methodology bölümünde "the hyperparameters you used, and any techniques you used to
improve performance" istiyor. ml_predict.py bilerek sabit ayarlar kullandı (learning_rate 0.05, num_leaves 63 ...).
Bu dosya şu soruyu cevaplıyor: "Ayarları sistematik olarak seçseydik sonuç değişir miydi?"

Yöntem: iç içe (nested) zaman sıralı doğrulama
---------------------------------------------
Dış katlar ml_predict.py ile aynı (test 2023; test 2024-01..2025-01). Test yılı ayar seçiminde HİÇ kullanılmaz.
Her dış katın eğitim döneminin içinde iki iç doğrulama bloğu var:
    iç blok 1: eğitimin sonundan önceki 8..4 ay  (öncesindeki her şeyle eğitilir)
    iç blok 2: eğitimin son 4 ayı                (öncesindeki her şeyle eğitilir)
Her aday ayar iki blokta denenir (erken durdurma o blokta), iki bloğun ortalama MAE'si ayarın puanıdır.
En iyi ayar seçilir, model ml_predict.py ile aynı şekilde tüm eğitim döneminde yeniden eğitilir ve test
yılında ölçülür.

Adaylar: 1. aday ml_predict.py'nin varsayılan ayarı, diğerleri aşağıdaki ızgaradan sabit tohumla rastgele seçilir
(random search; Bergstra & Bengio 2012). Ayar "LightGBM + maç bilgisi" modelinde seçilir ve aynı ayar "maç bilgisi
yok" modeline de uygulanır: iki model aynı ayarı kullanmalı ki maç bilgisinin katkısı adil ölçülsün.

Çıktılar: data/processed/ml_tune_trials.csv, ml_tune_results.csv, ml_tune_manifest.json, reports/ML_AYAR_ARAMASI.md
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import PROCESSED, ROOT  # noqa: E402
from ml_predict import BASE_FEATURES, FOLDS, LGB_PARAMS, MATCH_FEATURES, N_ROUNDS, SEED, metrics, subsets  # noqa: E402
from report_extensions import tr  # noqa: E402

REPORTS = ROOT / "reports"
GRID = {
    "num_leaves": [15, 31, 63, 127],
    "learning_rate": [0.02, 0.05, 0.1],
    "min_data_in_leaf": [20, 40, 100, 200],
    "feature_fraction": [0.7, 0.9, 1.0],
    "lambda_l2": [0.0, 1.0, 10.0],
}
DEFAULT = {k: LGB_PARAMS[k] for k in GRID}
INNER_MONTHS = 4


def candidate_configs(n: int, seed: int = SEED) -> list[dict]:
    """1. aday = varsayılan; kalanlar ızgaradan tekrarsız rastgele."""
    allc = [dict(zip(GRID, v)) for v in itertools.product(*GRID.values())]
    allc = [c for c in allc if c != DEFAULT]
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(allc), size=min(n - 1, len(allc)), replace=False)
    return [DEFAULT] + [allc[i] for i in pick]


def inner_blocks(t0: pd.Timestamp) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Dış katın eğitim sonu t0'dan geriye doğru iki ardışık 4 aylık doğrulama bloğu."""
    b2 = (t0 - pd.DateOffset(months=INNER_MONTHS), t0)
    b1 = (t0 - pd.DateOffset(months=2 * INNER_MONTHS), b2[0])
    return [b1, b2]


def params_with(cfg: dict) -> dict:
    return {**LGB_PARAMS, **cfg}


def inner_score(train: pd.DataFrame, t0: pd.Timestamp, cfg: dict, feats: list[str]) -> dict:
    maes, iters = [], []
    for s, e in inner_blocks(t0):
        a = train[train.datetime_local < s]
        b = train[(train.datetime_local >= s) & (train.datetime_local < e)]
        ds_a = lgb.Dataset(a[feats], a.speed, categorical_feature=["stadium"], free_raw_data=False)
        ds_b = lgb.Dataset(b[feats], b.speed, categorical_feature=["stadium"], reference=ds_a)
        bst = lgb.train(params_with(cfg), ds_a, N_ROUNDS, valid_sets=[ds_b],
                        callbacks=[lgb.early_stopping(100, verbose=False)])
        pred = bst.predict(b[feats], num_iteration=bst.best_iteration)
        maes.append(float(np.mean(np.abs(pred - b.speed.to_numpy()))))
        iters.append(int(bst.best_iteration))
    return dict(inner_mae=float(np.mean(maes)), inner_mae_block1=maes[0], inner_mae_block2=maes[1],
                best_iter_mean=float(np.mean(iters)))


def fit_final(train: pd.DataFrame, cfg: dict, feats: list[str]) -> lgb.Booster:
    """ml_predict.fit_lgb ile aynı: son %10 ile erken durdurma, sonra tümüyle yeniden eğitim."""
    tr_ = train.sort_values("datetime_local")
    cut = tr_.datetime_local.quantile(0.9)
    a, b = tr_[tr_.datetime_local < cut], tr_[tr_.datetime_local >= cut]
    ds_a = lgb.Dataset(a[feats], a.speed, categorical_feature=["stadium"], free_raw_data=False)
    ds_b = lgb.Dataset(b[feats], b.speed, categorical_feature=["stadium"], reference=ds_a)
    bst = lgb.train(params_with(cfg), ds_a, N_ROUNDS, valid_sets=[ds_b],
                    callbacks=[lgb.early_stopping(100, verbose=False)])
    n = max(bst.best_iteration, 100)
    return lgb.train(params_with(cfg), lgb.Dataset(tr_[feats], tr_.speed, categorical_feature=["stadium"]), n)


def run(d: pd.DataFrame, n_configs: int) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    cands = candidate_configs(n_configs)
    feats_m = BASE_FEATURES + MATCH_FEATURES
    trials, preds, chosen = [], [], {}
    for name, t0, t1 in FOLDS:
        train = d[d.datetime_local < t0]
        test = d[(d.datetime_local >= t0) & (d.datetime_local < t1)].copy()
        print(f"  {name}: {len(cands)} aday ayar x {len(inner_blocks(t0))} iç blok")
        for i, cfg in enumerate(cands):
            t = time.perf_counter()
            sc = inner_score(train, t0, cfg, feats_m)
            trials.append(dict(fold=name, config_id=i, is_default=i == 0, **cfg, **sc,
                               seconds=round(time.perf_counter() - t, 1)))
            print(f"    aday {i:2d} {cfg}: iç MAE {sc['inner_mae']:.4f}")
        tf = pd.DataFrame([r for r in trials if r["fold"] == name])
        best = tf.sort_values(["inner_mae", "config_id"]).iloc[0]
        cfg = {k: (int(best[k]) if isinstance(DEFAULT[k], int) else float(best[k])) for k in GRID}
        chosen[name] = dict(config_id=int(best.config_id), **cfg)
        print(f"    seçilen: aday {int(best.config_id)} {cfg}")
        for tag, feats in [("MLB_tuned", BASE_FEATURES), ("MLM_tuned", feats_m)]:
            test[f"pred_{tag}"] = fit_final(train, cfg, feats).predict(test[feats])
        test["fold"] = name
        preds.append(test)
    return pd.DataFrame(trials), pd.concat(preds, ignore_index=True), chosen


MODELS = {"pred_MLB": "LightGBM varsayılan, maç bilgisi yok", "pred_MLM": "LightGBM varsayılan + maç bilgisi",
          "pred_MLB_tuned": "LightGBM ayarlı, maç bilgisi yok", "pred_MLM_tuned": "LightGBM ayarlı + maç bilgisi"}


def evaluate(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for fold in [None] + [f[0] for f in FOLDS]:
        q = p if fold is None else p[p.fold == fold]
        for sname, sel in subsets(q).items():
            for col, label in MODELS.items():
                r = metrics(q.loc[sel, "speed"].to_numpy(), q.loc[sel, col].to_numpy())
                rows.append(dict(fold=fold or "İki kat birlikte", subset=sname, model=label, **r))
    return pd.DataFrame(rows)


def write_report(trials: pd.DataFrame, ev: pd.DataFrame, chosen: dict, manifest: dict) -> None:
    L = []
    add = L.append
    e = ev[ev.fold == "İki kat birlikte"].set_index(["subset", "model"])
    win = "Maç penceresi (-3..+3)"
    dflt, tuned = e.loc[(win, MODELS["pred_MLM"])].MAE, e.loc[(win, MODELS["pred_MLM_tuned"])].MAE
    dall, tall = e.loc[("Tüm saatler", MODELS["pred_MLM"])].MAE, e.loc[("Tüm saatler", MODELS["pred_MLM_tuned"])].MAE

    add("# LightGBM için zaman sıralı ayar araması\n")
    add("Bu dosya `python src/ml_tune.py` ile otomatik üretilir.\n")
    add("## 1. Kısa özet\n")
    add(f"- {manifest['n_configs']} aday ayar, her dış katın eğitim döneminin son 8 ayındaki iki iç blokta denendi "
        "(test yılı hiç kullanılmadı).")
    add(f"- Seçilen ayarla 'LightGBM + maç bilgisi' tüm test saatlerinde MAE {tr(dall, 3)} → {tr(tall, 3)}, maç "
        f"saatlerinde (-3..+3) {tr(dflt, 2)} → {tr(tuned, 2)} km/s.")
    rel = 100 * (tall - dall) / dall
    if abs(rel) < 2:
        add(f"- Fark küçük (tüm saatlerde %{tr(rel)}): varsayılan sabit ayarlar zaten iyi bir noktadaymış. Ana "
            "sonuçlar (ML_RAPORU.md) ayar seçimine duyarlı değil.")
    else:
        add(f"- Tüm saatlerde değişim %{tr(rel)}. Raporda ayarlı sonuçlar da verilmeli.")
    gb = e.loc[(win, MODELS["pred_MLB"])].MAE - dflt
    gt = e.loc[(win, MODELS["pred_MLB_tuned"])].MAE - tuned
    add(f"- Maç bilgisinin maç saatlerindeki kazancı: varsayılan ayarlarla {tr(gb, 2)} km/s, seçilen ayarlarla "
        f"{tr(gt, 2)} km/s." + (" Ana bulgu ayar seçimine bağlı değil.\n" if gb > 0 and gt > 0 else "\n"))

    add("## 2. Arama uzayı\n")
    add("| Ayar | Denenen değerler | Varsayılan (ml_predict.py) |")
    add("|---|---|---|")
    for k, v in GRID.items():
        add(f"| `{k}` | {', '.join(str(x) for x in v)} | {DEFAULT[k]} |")
    add("\nSabit kalanlar: amaç fonksiyonu L1 (MAE), bagging_fraction 0.9, en çok 1000 ağaç + erken durdurma (100 tur).\n")

    add("## 3. Seçilen ayarlar\n")
    add("| Dış kat | Seçilen aday | " + " | ".join(f"`{k}`" for k in GRID) + " |")
    add("|---|---|" + "---|" * len(GRID))
    for f, c in chosen.items():
        add(f"| {f} | {c['config_id']}{' (varsayılan)' if c['config_id'] == 0 else ''} | "
            + " | ".join(str(c[k]) for k in GRID) + " |")
    add("")
    add("### İç doğrulama puanları (düşük = iyi)\n")
    add("| Dış kat | Aday | " + " | ".join(f"`{k}`" for k in GRID) + " | İç MAE | Ortalama ağaç |")
    add("|---|---|" + "---|" * len(GRID) + "---|---|")
    for r in trials.sort_values(["fold", "inner_mae"]).itertuples(index=False):
        add(f"| {r.fold} | {r.config_id}{' (varsayılan)' if r.is_default else ''} | "
            + " | ".join(str(getattr(r, k)) for k in GRID) + f" | {tr(r.inner_mae, 4)} | {r.best_iter_mean:.0f} |")
    add("")

    add("## 4. Test sonuçları (iki test yılı birlikte, MAE / RMSE km/s)\n")
    subs = ["Tüm saatler", "Maçsız saatler", win, "Maç sonrası (+2..+3)"]
    add("| Model | " + " | ".join(subs) + " |")
    add("|---|" + "---|" * len(subs))
    for label in MODELS.values():
        add(f"| {label} | " + " | ".join(f"{tr(e.loc[(s, label)].MAE, 2)} / {tr(e.loc[(s, label)].RMSE, 2)}"
                                         for s in subs) + " |")
    add("\n## 5. Neden iç içe (nested) doğrulama?\n")
    add("- Ayarları test yılına bakarak seçseydik test sonucu iyimser olurdu (test verisi modele 'sızardı'). "
        "Burada ayarlar yalnızca eğitim döneminin içindeki bloklarda seçiliyor.")
    add("- Bloklar zaman sırasıyla: model her zaman geçmişle eğitilip gelecekte deneniyor, gerçek kullanıma uygun.")
    add("- Random search, tam ızgaraya göre çok daha az denemeyle iyi ayar bulmanın standart yolu.\n")
    add("## 6. Yeniden üretim\n")
    add("```powershell\n.\\.venv\\Scripts\\python.exe src/ml_predict.py\n.\\.venv\\Scripts\\python.exe src/ml_tune.py\n```\n")
    add(f"Sürümler: {json.dumps(manifest['versions'], ensure_ascii=False)}.")
    (REPORTS / "ML_AYAR_ARAMASI.md").write_text("\n".join(L), encoding="utf-8")


def main():
    from ml_predict import build_table
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n-configs", type=int, default=12)
    ap.add_argument("--no-report", action="store_true")
    args = ap.parse_args()
    print("Tablo kuruluyor (ml_predict.py ile aynı)...")
    d, _ = build_table()
    print(f"  {len(d):,} stadyum-saat")
    trials, p, chosen = run(d, args.n_configs)
    lg = pd.read_csv(PROCESSED / "ml_predictions.csv", parse_dates=["datetime_local"])
    p = p.merge(lg[["datetime_local", "stadium_id", "pred_MLB", "pred_MLM"]], on=["datetime_local", "stadium_id"],
                how="left", validate="one_to_one")
    if p.pred_MLM.isna().any() or len(lg) != len(p):
        sys.exit("ml_predictions.csv satırları eşleşmedi; önce `python src/ml_predict.py` çalıştırın.")
    ev = evaluate(p)
    print("\nMAE (km/s), iki test yılı birlikte:")
    print(ev[ev.fold == "İki kat birlikte"].pivot(index="model", columns="subset", values="MAE").round(3).to_string())
    PROCESSED.mkdir(parents=True, exist_ok=True)
    trials.to_csv(PROCESSED / "ml_tune_trials.csv", index=False)
    ev.to_csv(PROCESSED / "ml_tune_results.csv", index=False)
    manifest = dict(n_configs=args.n_configs, grid=GRID, default=DEFAULT, chosen=chosen,
                    inner_blocks_months=INNER_MONTHS,
                    versions={"python": sys.version.split()[0], "lightgbm": lgb.__version__, "pandas": pd.__version__})
    (PROCESSED / "ml_tune_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    if not args.no_report:
        write_report(trials, ev, chosen, manifest)
        print("\nBitti. Rapor: reports/ML_AYAR_ARAMASI.md")


if __name__ == "__main__":
    main()
