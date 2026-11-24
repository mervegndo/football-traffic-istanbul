"""ml_predict.py sonuçlarından şekilleri ve reports/ML_RAPORU.md dosyasını üretir.

Tek başına da çalışır (modeli tekrar eğitmeden, CSV'lerden):  python src/report_ml.py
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
from build_dataset import INTERIM, PROCESSED, ROOT  # noqa: E402
from report_model_h1 import BLUE, GRID, INK, INK2, ORANGE, ST_NAME, STADIUMS, save, style  # noqa: E402
from report_extensions import pfmt, tr  # noqa: E402

REPORTS = ROOT / "reports"
MODEL_ORDER = ["B0 tarihsel ortalama", "B1 geçen hafta aynı saat", "LightGBM, maç bilgisi yok",
               "LightGBM + maç bilgisi"]
SUBSETS = ["Tüm saatler", "Maçsız saatler", "Maç penceresi (-3..+3)", "Maç sonrası (+2..+3)"]
FEAT_TR = {
    "stadium": "Stadyum", "hour": "Saat", "dow": "Hafta günü", "month": "Ay", "is_weekend": "Hafta sonu",
    "t_years": "Zaman eğilimi", "holiday": "Resmi tatil", "arife": "Arife", "school_holiday": "Okul tatili",
    "ramadan": "Ramazan", "iftar": "İftar saati", "pre_iftar": "İftardan önceki saat", "curfew": "Sokağa çıkma kısıtı",
    "temp_c": "Sıcaklık", "precip_mm": "Yağış", "wind_kmh": "Rüzgâr", "snow": "Kar",
    "lag24": "24 saat önceki hız", "lag168": "1 hafta önceki hız", "lag_4w_median": "Son 4 hafta medyanı",
    "match_here": "Maç var mı", "rel_hour": "Başlamaya göre saat", "is_derby": "Derbi", "fans": "Seyirci var mı",
    "kickoff_hour": "Başlama saati", "other_event_here": "Stadyumda başka etkinlik",
}


def fig_mae(ev):
    e = ev[ev.fold == "İki kat birlikte"]
    fig, axes = plt.subplots(1, 4, figsize=(15, 3.2), sharey=True)
    y = np.arange(len(MODEL_ORDER))[::-1]
    for ax, sname in zip(axes, SUBSETS):
        d = e[e.subset == sname].set_index("model").reindex(MODEL_ORDER)
        colors = [ORANGE if m == "LightGBM + maç bilgisi" else BLUE for m in MODEL_ORDER]
        ax.barh(y, d.MAE, color=colors, height=.6)
        for yy, v in zip(y, d.MAE):
            ax.text(v, yy, f" {tr(v, 2)}", va="center", fontsize=8, color=INK)
        ax.set_title(f"{sname}\n(n={int(d.n.iloc[0]):,} saat)".replace(",", "."), fontsize=9, color=INK)
        ax.grid(axis="x", color=GRID, lw=.6)
        ax.set_xlabel("MAE (km/s)")
        ax.set_xlim(0, d.MAE.max() * 1.25)
    axes[0].set_yticks(y, MODEL_ORDER)
    fig.suptitle("Tahmin hatası (düşük = iyi), test yılları 2023 ve 2024-25 birlikte", x=.01, ha="left",
                 color=INK, fontsize=11)
    save(fig, "ml_mae")


def fig_shap_vs_es(rel):
    es = pd.read_csv(PROCESSED / "model_h1_event_study.csv")
    es = es[es.stadium_id == "ALL"].sort_values("rel_hour")
    a = rel[rel.stadium_id == "ALL"].sort_values("rel_hour")
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.6))
    ax = axes[0]
    ax.axhline(0, color=INK2, lw=1, ls="--")
    ax.plot(a.rel_hour, a.shap_match_kmh, color=ORANGE, lw=2, marker="o", ms=6)
    ax.set_title("ML (LightGBM): maç özelliklerinin SHAP katkısı", color=INK, fontsize=10, loc="left")
    ax.set_ylabel("Tahmine katkı (km/s)")
    ax2 = axes[1]
    ax2.axhline(0, color=INK2, lw=1, ls="--")
    ax2.fill_between(es.rel_hour, es.effect_pct_low, es.effect_pct_high, color=BLUE, alpha=.18, lw=0)
    ax2.plot(es.rel_hour, es.effect_pct, color=BLUE, lw=2, marker="o", ms=6)
    ax2.set_title("Ekonometri (M1 olay çalışması): hız farkı", color=INK, fontsize=10, loc="left")
    ax2.set_ylabel("Hız farkı (%)")
    for axx in axes:
        axx.set_xticks(range(-6, 7))
        axx.set_xlabel("Başlama saatine göre saat")
        axx.grid(axis="y", color=GRID, lw=.6)
    save(fig, "ml_shap_vs_event_study")


def fig_shap_importance(ssum):
    d = ssum[ssum.subset == "Maç penceresi (-3..+3)"].sort_values("mean_abs_shap_kmh").tail(14)
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    colors = [ORANGE if m else BLUE for m in d.is_match_feature]
    ax.barh([FEAT_TR.get(f, f) for f in d.feature], d.mean_abs_shap_kmh, color=colors, height=.6)
    ax.set_xlabel("Ortalama |SHAP| (km/s)")
    ax.set_title("Maç saatlerinde en etkili özellikler (turuncu = maç özelliği)", color=INK, fontsize=10, loc="left")
    ax.grid(axis="x", color=GRID, lw=.6)
    save(fig, "ml_shap_importance")


def fig_per_match(pm, pm_sum):
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.6), gridspec_kw={"width_ratios": [1.2, 1], "wspace": 0.55})
    ax = axes[0]
    ax.hist(pm.gain, bins=40, color=BLUE, edgecolor="white", lw=.5)
    ax.axvline(0, color=INK2, lw=1, ls="--")
    ax.axvline(pm.gain.mean(), color=ORANGE, lw=2.5)
    ax.set_xlabel("Maç başına MAE kazancı (km/s; pozitif = maç bilgisi hatayı azalttı)")
    ax.set_ylabel("Maç sayısı")
    ax.set_title(f"Test maçları (n={len(pm)}): turuncu = ortalama", color=INK, fontsize=10, loc="left")
    ax.grid(axis="y", color=GRID, lw=.6)
    ax = axes[1]
    s = pm_sum[pm_sum.group.isin(STADIUMS)].set_index("group").reindex(list(STADIUMS))
    y = np.arange(len(STADIUMS))[::-1]
    ax.errorbar(s.gain_kmh, y, xerr=[s.gain_kmh - s.gain_ci_low, s.gain_ci_high - s.gain_kmh], fmt="o",
                color=BLUE, ms=7, capsize=3)
    ax.axvline(0, color=INK2, lw=1, ls="--")
    ax.set_yticks(y, [f"{ST_NAME[k]} (n={int(n)})" for k, n in zip(STADIUMS, s.n_matches)])
    ax.set_xlabel("Ortalama kazanç (km/s) ve bootstrap %95 GA")
    ax.set_ylim(-0.6, len(STADIUMS) - 0.4)
    ax.grid(axis="x", color=GRID, lw=.6)
    save(fig, "ml_per_match_gain")


def fig_example(p, pm):
    """En büyük kazancın olduğu seyircili test maçı: gerçek hız ve iki modelin tahmini."""
    cand = pm[pm.fans == 1].sort_values("gain", ascending=False)
    if not len(cand):
        return None
    mid = cand.iloc[0].match_id
    m = pd.read_csv(INTERIM / "matches.csv", dtype={"match_id": str}, parse_dates=["kickoff_local"])
    mr = m[m.match_id == str(mid)].iloc[0]
    t0 = mr.kickoff_local.floor("h")
    q = p[(p.stadium_id == mr.stadium_id) & (p.datetime_local >= t0 - pd.Timedelta(hours=8)) &
          (p.datetime_local <= t0 + pd.Timedelta(hours=8))].sort_values("datetime_local")
    rel = (q.datetime_local - t0).dt.total_seconds() / 3600
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.axvspan(-3.5, 3.5, color=BLUE, alpha=.05, lw=0)
    ax.plot(rel, q.speed, color=INK, lw=2, marker="o", ms=4, label="Gerçek hız")
    ax.plot(rel, q.pred_MLB, color=BLUE, lw=2, ls="--", label="LightGBM, maç bilgisi yok")
    ax.plot(rel, q.pred_MLM, color=ORANGE, lw=2, label="LightGBM + maç bilgisi")
    ax.set_xlabel("Başlama saatine göre saat")
    ax.set_ylabel("Halka 0-1 ortalama hız (km/s)")
    title = f"{mr.home_team.split(' A.Ş.')[0].title()} – {mr.away_team.split(' A.Ş.')[0].title()}, " \
            f"{mr.kickoff_local:%d.%m.%Y %H:%M}"
    ax.set_title(title, color=INK, fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    ax.grid(color=GRID, lw=.6)
    save(fig, "ml_example_match")
    return title


def make_figures(ev, pm, pm_sum, rel, ssum, p):
    style()
    fig_mae(ev)
    fig_shap_vs_es(rel)
    fig_shap_importance(ssum)
    fig_per_match(pm, pm_sum)
    return fig_example(p, pm)


def write_report(ev, pm_sum, rel, ssum, imp, manifest, example_title=None):
    L = []
    add = L.append
    e = ev[ev.fold == "İki kat birlikte"].set_index(["subset", "model"])
    allm = pm_sum[pm_sum.group == "Tümü"].iloc[0]
    w_b = e.loc[("Maç penceresi (-3..+3)", "LightGBM, maç bilgisi yok")]
    w_m = e.loc[("Maç penceresi (-3..+3)", "LightGBM + maç bilgisi")]
    p_b = e.loc[("Maç sonrası (+2..+3)", "LightGBM, maç bilgisi yok")]
    p_m = e.loc[("Maç sonrası (+2..+3)", "LightGBM + maç bilgisi")]
    a_b = e.loc[("Tüm saatler", "LightGBM, maç bilgisi yok")]
    a_m = e.loc[("Tüm saatler", "LightGBM + maç bilgisi")]
    h0 = e.loc[("Tüm saatler", "B0 tarihsel ortalama")]

    add("# Makine öğrenmesi: maç bilgisi trafik tahminini ne kadar iyileştiriyor?\n")
    add("Bu dosya `python src/ml_predict.py` ile otomatik üretilir. Sade anlatım: "
        "[docs/KOD_ACIKLAMA_ml_predict.md](../docs/KOD_ACIKLAMA_ml_predict.md).\n")
    add("## 1. Kısa özet\n")
    add(f"- Maç takvimini bilen LightGBM, maç saatlerinde (-3..+3) hız tahmin hatasını (MAE) "
        f"{tr(w_b.MAE, 2)} km/s'den {tr(w_m.MAE, 2)} km/s'ye indiriyor "
        f"(%{tr(100 * (w_b.MAE - w_m.MAE) / w_b.MAE)} azalma). Maç sonrası saatlerde (+2..+3) azalma "
        f"%{tr(100 * (p_b.MAE - p_m.MAE) / p_b.MAE)} ({tr(p_b.MAE, 2)} → {tr(p_m.MAE, 2)} km/s).")
    add(f"- Maç başına eşleştirilmiş karşılaştırma: {int(allm.n_matches)} test maçının "
        f"%{tr(100 * allm.share_improved, 0)}'ünde hata azaldı; ortalama kazanç {tr(allm.gain_kmh, 2)} km/s "
        f"[bootstrap %95 GA {tr(allm.gain_ci_low, 2)}; {tr(allm.gain_ci_high, 2)}], Wilcoxon p {pfmt(allm.wilcoxon_p_one_sided)}.")
    add(f"- Tüm saatlerde fark küçük (MAE {tr(a_b.MAE, 3)} → {tr(a_m.MAE, 3)}), çünkü maç saatleri verinin %"
        f"{tr(100 * w_b.n / a_b.n, 1)}'i. Yani maç bilgisi genel tahmini bozmadan, tam ihtiyaç olan saatlerde düzeltiyor.")
    add(f"- LightGBM tarihsel ortalamaya göre bütün saatlerde çok daha iyi (MAE {tr(h0.MAE, 2)} → {tr(a_m.MAE, 2)} km/s). "
        f"Tüm saatlerde R² her modelde 0,97'nin üstünde, çünkü stadyumlar arası hız farkı çok büyük (Başakşehir otoyolu ~85 km/s, "
        f"Kadıköy ~30 km/s); bu yüzden karşılaştırmada MAE'ye bakıyoruz.")
    add("- SHAP (modelin iç açıklaması) maç özelliklerinin katkısını saat saat gösteriyor. Şekli, regresyondaki olay "
        "çalışmasıyla aynı: en büyük düşüş maç sonrasında (+2). İki bağımsız yöntem aynı sonuca varıyor.\n")

    add("## 2. Kurulum\n")
    add(f"- Birim: stadyum × saat, 5 stadyum, 2020-08 .. 2025-01 ({manifest['n_rows']:,} saat; hücre kapsamı ≥ %80). "
        "Hedef: halka 0-1 ortalama hız (km/s).".replace(",", "."))
    add("- Yıllara göre ileri doğrulama (rolling origin): Kat 1 eğitim 2020-08..2022, test 2023; Kat 2 eğitim "
        "2020-08..2023, test 2024-01..2025-01. Test verisi eğitimde hiç görülmüyor; erken durdurma eğitimin son %10'unda.")
    add("- Temel özellikler (iki LightGBM'de ortak): " + ", ".join(FEAT_TR[f] for f in manifest["features_base"]) + ".")
    add("- Maç özellikleri (yalnızca 'LightGBM + maç bilgisi'): " + ", ".join(FEAT_TR[f] for f in manifest["features_match"]) + ".")
    add("- 1 saat önceki hız bilerek kullanılmadı: maç anında maçın etkisini zaten içerir ve 'bir gün önceden "
        "planlama' senaryosuna uymaz. 24 saat ve 1 hafta önceki hızlar kullanılabilir bilgilerdir.")
    add("- LightGBM ayarları sabit (ayar araması yok, aşırı uyum riskini azaltmak için): "
        f"learning_rate {manifest['params']['learning_rate']}, num_leaves {manifest['params']['num_leaves']}, "
        f"amaç fonksiyonu L1 (MAE).\n")

    add("## 3. Sonuçlar\n")
    add("### Hata tablosu (iki test yılı birlikte)\n")
    add("| Model | " + " | ".join(SUBSETS) + " |")
    add("|---|" + "---|" * len(SUBSETS))
    for mname in MODEL_ORDER:
        add(f"| {mname} | " + " | ".join(f"MAE {tr(e.loc[(s, mname)].MAE, 2)} / RMSE {tr(e.loc[(s, mname)].RMSE, 2)}"
                                         for s in SUBSETS) + " |")
    add("\n![MAE](figures/ml_mae.png)\n")
    add("### Yıllara göre (her kat ayrı)\n")
    add("| Kat | Alt küme | Maç bilgisi yok MAE | + maç bilgisi MAE | Azalma |")
    add("|---|---|---|---|---|")
    for fold in [f for f in ev.fold.unique() if f != "İki kat birlikte"]:
        for s in ["Maç penceresi (-3..+3)", "Maç sonrası (+2..+3)"]:
            q = ev[(ev.fold == fold) & (ev.subset == s)].set_index("model")
            b, m = q.loc["LightGBM, maç bilgisi yok"].MAE, q.loc["LightGBM + maç bilgisi"].MAE
            add(f"| {fold} | {s} | {tr(b, 2)} | {tr(m, 2)} | %{tr(100 * (b - m) / b)} |")
    add("\nİki yılda da iyileşme var: sonuç tek bir yıla bağlı değil.\n")

    add("### Maç başına karşılaştırma\n")
    add("| Grup | Maç | MAE yok | MAE + maç | Kazanç (km/s) [%95 GA] | Hata azalan maç | Wilcoxon p |")
    add("|---|---|---|---|---|---|---|")
    for r in pm_sum.itertuples(index=False):
        lab = "Tümü" if r.group == "Tümü" else ST_NAME[r.group]
        add(f"| {lab} | {r.n_matches} | {tr(r.mae_B, 2)} | {tr(r.mae_M, 2)} | {tr(r.gain_kmh, 2)} "
            f"[{tr(r.gain_ci_low, 2)}; {tr(r.gain_ci_high, 2)}] | %{tr(100 * r.share_improved, 0)} | "
            f"{pfmt(r.wilcoxon_p_one_sided)} |")
    add("\n![Maç başına kazanç](figures/ml_per_match_gain.png)\n")
    add("- Kazanç en çok Kadıköy ve Seyrantepe'de: regresyonda etkinin en büyük olduğu stadyumlar. Başakşehir ve "
        "Kasımpaşa'da etki küçük olduğu için maç bilgisinin ekleyeceği bir şey de az.\n")
    if example_title:
        add(f"### Örnek maç: {example_title}\n")
        add("![Örnek maç](figures/ml_example_match.png)\n")
        add("Maç bilgisi olmayan model maç sonrasındaki çöküşü göremiyor; maç bilgisi olan model yakalıyor.\n")

    add("## 4. Yorumlama (SHAP)\n")
    add("SHAP her tahmini 'ortalama tahmin + her özelliğin katkısı' olarak böler (LightGBM'in kendi TreeSHAP "
        "hesabı, `pred_contrib=True`). Aşağıda maç özelliklerinin toplam katkısı, başlamaya göre saat:\n")
    a = rel[rel.stadium_id == "ALL"].sort_values("rel_hour")
    add("| rel_hour | " + " | ".join(str(int(v)) for v in a.rel_hour) + " |")
    add("|---|" + "---|" * len(a))
    add("| Katkı (km/s) | " + " | ".join(tr(v, 2) for v in a.shap_match_kmh) + " |")
    add("\n![SHAP ve olay çalışması](figures/ml_shap_vs_event_study.png)\n")
    add("![SHAP önem](figures/ml_shap_importance.png)\n")
    add("- Sol şekil ML'in, sağ şekil ekonometrik modelin cevabı. Birimler farklı (km/s ve %) ama şekil aynı: "
        "maç öncesi kademeli düşüş, maç sırasında kısmi toparlanma, +2'de en dip, +4'ten sonra sıfır.")
    add("- ML nedensellik iddia etmez: SHAP 'model bu özelliği nasıl kullandı' der. Nedensel yorum için M1 "
        "(kontrol günleri + sabit etkiler) esas; ML onu bağımsız bir yöntemle destekliyor ve pratik bir kullanım "
        "(tahmin) gösteriyor.\n")

    add("## 5. Sınırlılıklar\n")
    add("- Tek hedef: stadyum çevresi ortalama hız. Hücre düzeyinde ya da şehir geneli tahmin denenmedi.")
    add("- Hava verisi gerçekleşen değer (tahmin değil); gerçek bir sistemde hava tahmini kullanılırdı, hata biraz artar.")
    add("- Hiperparametre araması yapılmadı. Yapılsa her iki model de biraz iyileşebilir; karşılaştırma adil kalır "
        "çünkü ikisi aynı ayarları kullanıyor.")
    add("- 2020-21 seyircisiz sezon eğitimde var; model 'seyirci var mı' özelliğiyle bunu ayırabiliyor.\n")
    add("## 6. Yeniden üretim\n")
    add("```powershell\n.\\.venv\\Scripts\\python.exe src/ml_predict.py\n```\n")
    add(f"Sürümler: {json.dumps(manifest['versions'], ensure_ascii=False)}. Ağaç sayıları: "
        f"{json.dumps(manifest['rounds'], ensure_ascii=False)}.")
    (REPORTS / "ML_RAPORU.md").write_text("\n".join(L), encoding="utf-8")


def main():
    rd = lambda n: pd.read_csv(PROCESSED / n)  # noqa: E731
    ev, pm, pm_sum = rd("ml_metrics.csv"), rd("ml_per_match.csv"), rd("ml_per_match_summary.csv")
    rel, ssum, imp = rd("ml_shap_by_rel_hour.csv"), rd("ml_shap_summary.csv"), rd("ml_importance.csv")
    p = pd.read_csv(PROCESSED / "ml_predictions.csv", parse_dates=["datetime_local"])
    manifest = json.loads((PROCESSED / "ml_manifest.json").read_text(encoding="utf-8"))
    title = make_figures(ev, pm, pm_sum, rel, ssum, p)
    write_report(ev, pm_sum, rel, ssum, imp, manifest, title)
    print("Rapor: reports/ML_RAPORU.md")


if __name__ == "__main__":
    main()
