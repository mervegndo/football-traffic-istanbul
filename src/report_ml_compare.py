"""ml_compare.py sonuçlarından şekli ve reports/ML_KARSILASTIRMA.md dosyasını üretir.

Tek başına da çalışır (modelleri tekrar eğitmeden, CSV'lerden):  python src/report_ml_compare.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import PROCESSED, ROOT  # noqa: E402
from report_extensions import pfmt, tr  # noqa: E402
from report_model_h1 import BLUE, GRID, INK, INK2, ORANGE, save, style  # noqa: E402

REPORTS = ROOT / "reports"
LEARNERS = ["Ridge", "Random Forest", "LightGBM"]
SUBSETS = ["Tüm saatler", "Maçsız saatler", "Maç penceresi (-3..+3)", "Maç sonrası (+2..+3)"]
ORDER = ["B0 tarihsel ortalama", "B1 geçen hafta aynı saat",
         "Ridge, maç bilgisi yok", "Ridge + maç bilgisi",
         "Random Forest, maç bilgisi yok", "Random Forest + maç bilgisi",
         "LightGBM, maç bilgisi yok", "LightGBM + maç bilgisi"]


def make_figure(ev: pd.DataFrame) -> None:
    style()
    e = ev[ev.fold == "İki kat birlikte"].set_index(["subset", "model"])
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6), sharey=False)
    x = np.arange(len(LEARNERS))
    for ax, s in zip(axes, ["Tüm saatler", "Maç penceresi (-3..+3)", "Maç sonrası (+2..+3)"]):
        b = [e.loc[(s, f"{l}, maç bilgisi yok")].MAE for l in LEARNERS]
        m = [e.loc[(s, f"{l} + maç bilgisi")].MAE for l in LEARNERS]
        ax.bar(x - .19, b, .36, color=BLUE, label="maç bilgisi yok")
        ax.bar(x + .19, m, .36, color=ORANGE, label="+ maç bilgisi")
        for xx, v in zip(x - .19, b):
            ax.text(xx, v, tr(v, 2), ha="center", va="bottom", fontsize=8, color=INK)
        for xx, v in zip(x + .19, m):
            ax.text(xx, v, tr(v, 2), ha="center", va="bottom", fontsize=8, color=INK)
        h0 = e.loc[(s, "B0 tarihsel ortalama")].MAE
        ax.axhline(h0, color=INK2, lw=1, ls="--")
        ax.text(len(LEARNERS) - .5, h0, " B0", va="bottom", ha="right", fontsize=8, color=INK2)
        ax.set_xticks(x, LEARNERS)
        ax.set_title(s, color=INK, fontsize=10, loc="left")
        ax.set_ylabel("MAE (km/s)")
        ax.set_ylim(0, max(max(b), h0) * 1.32)
        ax.grid(axis="y", color=GRID, lw=.6)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left", ncol=2)
    fig.suptitle("Üç yöntem, iki özellik seti: tahmin hatası (düşük = iyi), test yılları birlikte",
                 x=.01, ha="left", color=INK, fontsize=11)
    save(fig, "ml_compare")


def write_report(ev: pd.DataFrame, gains: pd.DataFrame, pairs: pd.DataFrame, manifest: dict) -> None:
    L = []
    add = L.append
    e = ev[ev.fold == "İki kat birlikte"].set_index(["subset", "model"])
    win = "Maç penceresi (-3..+3)"
    best_all = min(ORDER, key=lambda m: e.loc[("Tüm saatler", m)].MAE)
    best_win = min(ORDER, key=lambda m: e.loc[(win, m)].MAE)
    g = gains.set_index("learner")

    add("# Farklı ML yöntemlerinin karşılaştırılması: Ridge, Random Forest, LightGBM\n")
    add("Bu dosya `python src/ml_compare.py` ile otomatik üretilir. LightGBM sonuçları `ml_predict.py`'den "
        "(`reports/ML_RAPORU.md`) gelir; buradaki satırlar, katlar ve test saatleri onunla birebir aynıdır.\n")
    add("## 1. Kısa özet\n")
    add(f"- Tüm test saatlerinde en düşük hata: **{best_all}** "
        f"(MAE {tr(e.loc[('Tüm saatler', best_all)].MAE, 3)} km/s). Maç saatlerinde (-3..+3) en düşük hata: "
        f"**{best_win}** (MAE {tr(e.loc[(win, best_win)].MAE, 2)} km/s).")
    parts = [f"{l} %{tr(g.loc[l].gain_pct)} (maç başına, %{tr(100 * g.loc[l].share_improved, 0)} maçta iyileşme)"
             for l in LEARNERS]
    if all(g.loc[l].gain_kmh > 0 and g.loc[l].ci_low > 0 for l in LEARNERS):
        add("- Maç bilgisi üç yöntemin hepsinde maç saatlerindeki hatayı azaltıyor: " + "; ".join(parts) + ". "
            "Yani 'maç takvimi tahmini iyileştiriyor' sonucu tek bir algoritmaya bağlı değil.")
    else:
        add("- Maç bilgisinin maç saatlerindeki etkisi yöntemlere göre farklı (güven aralığı sıfırı kapsayan ya da "
            "negatif olan var): " + "; ".join(parts) + ".")
    add("- Maç bilgili yöntemlerin birbirine karşı eşleştirilmiş testi (aynı test maçları, Wilcoxon, Holm) "
        "bölüm 4'te.\n")

    add("## 2. Kurulum\n")
    add("- Veri, hedef, katlar ve özellikler `ML_RAPORU.md` bölüm 2 ile aynı (stadyum × saat, halka 0-1 ortalama hız; "
        "Kat 1 test 2023, Kat 2 test 2024-01..2025-01).")
    add("- **Ridge** (doğrusal + L2 cezası): ağaçlar etkileşimi kendisi öğrenir, doğrusal model öğrenemez. Bu yüzden "
        "stadyum × saat, stadyum × hafta günü ve ay 0/1 sütunları; maç modelinde ayrıca stadyum × göreli saat "
        "(−6..+6), seyirci × göreli saat, derbi × göreli saat ve 'stadyumda başka etkinlik' sütunları eklendi. "
        f"Sütun sayısı: maç bilgisi yok {manifest['n_ridge_features']['B']}, maç bilgisiyle "
        f"{manifest['n_ridge_features']['M']}. Sayısal değişkenler eğitim ortalaması/standart sapmasıyla ölçeklendi; "
        "eksik gecikmeli hız eğitim medyanıyla dolduruldu ve 'eksik' bayrağı eklendi.")
    alphas = ", ".join(f"{k.split('|')[0].split(' (')[0]} {k.split('|')[1]}: {v}" for k, v in manifest["ridge_alpha"].items())
    add(f"- Ridge ceza katsayısı alpha {manifest['ridge_alphas_grid']} içinden, eğitimin zamanca son %10'undaki "
        f"MAE'ye göre seçildi, sonra tüm eğitimde yeniden eğitildi (LightGBM'in erken durdurmasıyla aynı kural). "
        f"Seçilen değerler: {alphas}.")
    rf = manifest["rf_params"]
    add(f"- **Random Forest** (bagging): {rf['n_estimators']} ağaç, yaprakta en az {rf['min_samples_leaf']} gözlem, "
        f"her bölmede özelliklerin %{int(100 * rf['max_features'])}'i, her ağaç eğitimin %"
        f"{int(100 * rf['max_samples'])}'iyle. Ayar araması yok (LightGBM gibi). Özellikler LightGBM ile aynı.")
    add("- **LightGBM** (boosting): `ml_predict.py` ayarları, değişmedi.")
    add("- Kayıp fonksiyonları farklı: LightGBM L1 (MAE), Ridge ve Random Forest kare hata. Bu, ölçü MAE olduğu için "
        "LightGBM'e küçük bir avantaj sağlayabilir; sınırlılıklarda not edildi.\n")

    add("## 3. Hata tablosu (iki test yılı birlikte)\n")
    add("| Model | " + " | ".join(SUBSETS) + " |")
    add("|---|" + "---|" * len(SUBSETS))
    for mname in ORDER:
        cells = []
        for s in SUBSETS:
            r = e.loc[(s, mname)]
            txt = f"MAE {tr(r.MAE, 2)} / RMSE {tr(r.RMSE, 2)}"
            cells.append(f"**{txt}**" if mname == min(ORDER, key=lambda m: e.loc[(s, m)].MAE) else txt)
        add(f"| {mname} | " + " | ".join(cells) + " |")
    add("\nKalın = o sütundaki en düşük MAE.\n")
    add("![ML karşılaştırma](figures/ml_compare.png)\n")

    add("### Yıllara göre, maç penceresi (-3..+3) MAE\n")
    folds = [f for f in ev.fold.unique() if f != "İki kat birlikte"]
    add("| Yöntem | " + " | ".join(f"{f}: yok → + maç" for f in folds) + " |")
    add("|---|" + "---|" * len(folds))
    for l in LEARNERS:
        cells = []
        for f in folds:
            q = ev[(ev.fold == f) & (ev.subset == win)].set_index("model")
            b, m = q.loc[f"{l}, maç bilgisi yok"].MAE, q.loc[f"{l} + maç bilgisi"].MAE
            cells.append(f"{tr(b, 2)} → {tr(m, 2)} (%{tr(100 * (b - m) / b)} azalma)")
        add(f"| {l} | " + " | ".join(cells) + " |")
    add("")

    add("## 4. Maç bazında karşılaştırma\n")
    add("Her test maçı için pencere (-3..+3) MAE'si hesaplandı (en az 4 saat; `ml_predict.py` ile aynı kural).\n")
    add("**(a) Maç bilgisinin kazancı, yönteme göre**\n")
    add("| Yöntem | Maç | MAE yok | MAE + maç | Kazanç km/s [%95 GA] | Kazanç % | Hata azalan maç | Wilcoxon p (tek yönlü) |")
    add("|---|---|---|---|---|---|---|---|")
    for l in LEARNERS:
        r = g.loc[l]
        add(f"| {l} | {int(r.n_matches)} | {tr(r.mae_without, 2)} | {tr(r.mae_with, 2)} | {tr(r.gain_kmh, 2)} "
            f"[{tr(r.ci_low, 2)}; {tr(r.ci_high, 2)}] | %{tr(r.gain_pct)} | %{tr(100 * r.share_improved, 0)} | "
            f"{pfmt(r.wilcoxon_p_one_sided)} |")
    add("\n**(b) Maç bilgili yöntemler birbirine karşı** (fark = A'nın MAE'si − B'nin MAE'si; negatif = A daha iyi)\n")
    add("| A | B | Maç | Ortalama fark km/s [%95 GA] | A'nın daha iyi olduğu maç | Wilcoxon p (iki yönlü) | Holm p |")
    add("|---|---|---|---|---|---|---|")
    for r in pairs.itertuples(index=False):
        add(f"| {r.model_a} | {r.model_b} | {r.n_matches} | {tr(r.mean_mae_diff, 2)} [{tr(r.ci_low, 2)}; "
            f"{tr(r.ci_high, 2)}] | %{tr(100 * r.share_a_better, 0)} | {pfmt(r.wilcoxon_p_two_sided)} | {pfmt(r.holm_p)} |")
    add("")

    add("## 5. Yorum için notlar\n")
    add("- Doğrusal model (Ridge) etkileşimleri elle verildiğinde maç etkisini yakalayabiliyor; ağaç modelleri aynı "
        "bilgiyi ham özelliklerden kendileri öğreniyor. Fark, yöntemin esnekliğinden geliyor.")
    add("- Boosting (LightGBM) ve bagging (Random Forest) aynı ağaç fikrini farklı biçimde birleştirir: bagging "
        "bağımsız ağaçların ortalamasını alır (varyansı azaltır), boosting ağaçları sırayla ekleyip önceki hataları "
        "düzeltir (yanlılığı azaltır).")
    add("- Nedensel yorum yine M1 regresyonuna aittir; bu karşılaştırma yalnızca tahmin başarısını ölçer.\n")
    add("## 6. Sınırlılıklar\n")
    add("- Hiperparametre araması yalnızca Ridge'in alpha değeri için yapıldı; Random Forest ve LightGBM sabit ayarlı.")
    add("- Kayıp fonksiyonları farklı (L1 ve kare hata).")
    add("- Hava verisi gerçekleşen değer; gerçek bir tahmin sisteminde hava tahmini kullanılırdı.\n")
    add("## 7. Yeniden üretim\n")
    add("```powershell\n.\\.venv\\Scripts\\python.exe src/ml_predict.py\n.\\.venv\\Scripts\\python.exe src/ml_compare.py\n```\n")
    add(f"Sürümler: {json.dumps(manifest['versions'], ensure_ascii=False)}. Eğitim süreleri (sn): "
        f"{json.dumps(manifest['fit_seconds'], ensure_ascii=False)}.")
    (REPORTS / "ML_KARSILASTIRMA.md").write_text("\n".join(L), encoding="utf-8")


def main():
    ev = pd.read_csv(PROCESSED / "ml_compare_metrics.csv")
    gains = pd.read_csv(PROCESSED / "ml_compare_gain_by_learner.csv")
    pairs = pd.read_csv(PROCESSED / "ml_compare_pairwise.csv")
    manifest = json.loads((PROCESSED / "ml_compare_manifest.json").read_text(encoding="utf-8"))
    make_figure(ev)
    write_report(ev, gains, pairs, manifest)
    print("Rapor: reports/ML_KARSILASTIRMA.md")


if __name__ == "__main__":
    main()
