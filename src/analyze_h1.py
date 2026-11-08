"""Reproduce H1, hourly figures and clean +/-24-hour placebo tests.

Run from the project root: python src/analyze_h1.py
Tables go to data/processed; the report and exportable figures go to reports.
The primary family is three one-sided diff_kmh tests (Holm). Percentage tests are supporting.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import statsmodels
from scipy.stats import wilcoxon
from statsmodels.stats.multitest import multipletests

from build_dataset import ROOT, INTERIM, PROCESSED, build_effects, load_matches, window_hours
from control_days import select_controls

WINDOWS = ("pre", "during", "post")
METRICS = ("diff_kmh", "diff_pct")
LABELS = {"pre": "Maç öncesi", "during": "Maç sırası", "post": "Maç sonrası"}
SEED = 20261108
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"


def bootstrap_medians(values, n_boot, rng, clusters=None):
    """Resample whole match rows; optionally keep same-date matches together."""
    values = np.asarray(values, dtype=float)
    if values.ndim == 1:
        values = values[:, None]
    if len(values) == 0:
        return np.full((2, values.shape[1]), np.nan)
    estimates = np.empty((n_boot, values.shape[1]))
    if clusters is None:
        for start in range(0, n_boot, 250):
            batch = min(250, n_boot - start)
            idx = rng.integers(0, len(values), size=(batch, len(values)))
            estimates[start:start + batch] = np.nanmedian(values[idx], axis=1)
    else:
        clusters = np.asarray(clusters)
        blocks = [np.flatnonzero(clusters == key) for key in pd.unique(clusters)]
        for i in range(n_boot):
            idx = np.concatenate([blocks[j] for j in rng.integers(0, len(blocks), len(blocks))])
            estimates[i] = np.nanmedian(values[idx], axis=0)
    return np.nanpercentile(estimates, [2.5, 97.5], axis=0)


def signed_rank(values, alternative):
    values = np.asarray(values, dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Test inputs must be finite; missing values require an explicit exclusion")
    # Avoid assigning different ranks to floating-point copies of the same difference.
    ranked = np.round(values, 10)
    if len(ranked) < 3:
        return np.nan, np.nan
    if not np.any(ranked):
        return 0.0, 1.0
    result = wilcoxon(ranked, alternative=alternative, zero_method="wilcox", method="auto", correction=False)
    return float(result.statistic), float(result.pvalue)


def correct_tests(table):
    table = table.copy()
    table["p_holm_metric"] = np.nan
    # One family per metric: 3 primary windows, or 6 placebo offset x window comparisons.
    for _, idx in table.groupby("metric", sort=False).groups.items():
        p = table.loc[idx, "p_raw"]
        table.loc[idx, "p_holm_metric"] = multipletests(p.fillna(1), method="holm")[1]
    table["p_holm_all_metrics"] = multipletests(table.p_raw.fillna(1), method="holm")[1]
    table.loc[table.p_raw.isna(), ["p_holm_metric", "p_holm_all_metrics"]] = np.nan
    return table


def summarize(effects, scenario, n_boot, rng, alternative="less", date_cluster=False):
    if effects.duplicated(["match_id", "window"]).any():
        raise ValueError("Each test must have one observation per match and window")
    columns = pd.MultiIndex.from_product([METRICS, WINDOWS])
    wide = effects.pivot(index="match_id", columns="window", values=list(METRICS)).reindex(columns=columns)
    ci = bootstrap_medians(wide.to_numpy(), n_boot, rng)
    cluster_ci = np.full_like(ci, np.nan)
    dates = effects.drop_duplicates("match_id").set_index("match_id").kickoff_local.reindex(wide.index).dt.normalize()
    if date_cluster:
        cluster_ci = bootstrap_medians(wide.to_numpy(), n_boot, rng, dates.to_numpy())
    rows = []
    for j, (metric, window) in enumerate(columns):
        d = wide[(metric, window)].dropna().to_numpy()
        statistic, p = signed_rank(d, alternative)
        rows.append({"scenario": scenario, "metric": metric, "window": window, "alternative": alternative,
                     "n_matches": len(d), "n_negative": int((d < 0).sum()), "n_positive": int((d > 0).sum()),
                     "n_zero_rank": int((np.round(d, 10) == 0).sum()),
                     "median": float(np.median(d)) if len(d) else np.nan,
                     "ci_low": ci[0, j], "ci_high": ci[1, j],
                     "date_cluster_ci_low": cluster_ci[0, j], "date_cluster_ci_high": cluster_ci[1, j],
                     "n_match_dates": dates[wide[(metric, window)].notna()].nunique(),
                     "wilcoxon_statistic": statistic, "p_raw": p})
    return correct_tests(pd.DataFrame(rows))


def shift_fixtures(matches, hours):
    shifted = matches.copy()
    shifted["kickoff_local"] = shifted.kickoff_local + pd.Timedelta(hours=hours)
    shifted["date"] = shifted.kickoff_local.dt.normalize()
    return shifted


def placebo_effects(tc, panel, matches, main_ids, sh, calendar, curfews):
    actual_dates = set(matches.date.dt.date)
    known_dates = set(pd.to_datetime(calendar.date).dt.date)
    holidays = set(pd.to_datetime(calendar.loc[
        (calendar.is_public_holiday == 1) | (calendar.is_arife == 1), "date"]).dt.date)
    tables, audits, links = [], [], []
    for shift in (-24, 24):
        scenario = "placebo_minus24" if shift < 0 else "placebo_plus24"
        pseudo = shift_fixtures(matches[matches.match_id.isin(main_ids)], shift)
        keep = []
        for row in pseudo.itertuples(index=False):
            dates = {h.date() for h in window_hours(row.kickoff_local)}
            reason = ("outside_calendar" if not dates.issubset(known_dates)
                      else "actual_stadium_match_day" if dates & actual_dates
                      else "holiday_or_arife" if dates & holidays else "")
            if reason:
                audits.append({"scenario": scenario, "match_id": row.match_id, "stadium_id": row.stadium_id,
                               "kickoff_local": row.kickoff_local, "retained": 0,
                               "exclusion_reason": reason, "n_controls": 0})
            else:
                keep.append(row.match_id)
        eligible = pseudo[pseudo.match_id.isin(keep)]
        cd, audit, _ = select_controls(eligible, sh, calendar, curfews, blackout_dates=actual_dates)
        audits.extend({"scenario": scenario, **row} for row in audit)
        links.extend({"scenario": scenario, **row} for row in cd)
        print(f"{scenario}: {len(eligible)} ordinary fake days; {sum(r['retained'] for r in audit)} matched", flush=True)
        if cd:
            _, w, _ = build_effects(tc, panel, eligible, pd.DataFrame(cd))
            w = w[(w.ring_group == "r01") & (w.eligible_h1 == 1)].copy()
            w["scenario"] = scenario
            tables.append(w)
    return pd.concat(tables, ignore_index=True), pd.DataFrame(audits), pd.DataFrame(links)


def independent_checks(tc, panel, matches, controls, effects):
    """Rebuild five sampled r01 matches from raw cell lookups, without build_effects aggregation."""
    ids = sorted(effects.match_id.unique())
    chosen = np.random.default_rng(SEED).choice(ids, min(5, len(ids)), replace=False)
    sample = matches[matches.match_id.isin(chosen)]
    required = set()
    for row in sample.itertuples(index=False):
        required.update(window_hours(row.kickoff_local))
        clock = row.kickoff_local.floor("h") - row.date
        for day in controls.loc[controls.match_id == row.match_id, "control_date"]:
            required.update(window_hours(pd.Timestamp(day) + clock))
    raw = tc[tc.datetime_local.isin(required)]
    if raw.duplicated(["stadium_id", "geohash", "datetime_local"]).any():
        raise ValueError("Duplicated raw cell-hour in the validation sample")
    lookup = raw.set_index(["stadium_id", "geohash", "datetime_local"]).avg_speed
    for row in sample.itertuples(index=False):
        cells = panel.loc[panel.in_panel & (panel.stadium_id == row.stadium_id) & (panel.ring <= 1), "geohash"]
        clock = row.kickoff_local.floor("h") - row.date
        ctrl = pd.to_datetime(controls.loc[controls.match_id == row.match_id, "control_date"]) + clock
        for window, hours in (("pre", range(-3, 0)), ("during", range(0, 2)), ("post", range(2, 4))):
            pairs = []
            for gh in cells:
                for hour in hours:
                    speed = lookup.get((row.stadium_id, gh, row.kickoff_local.floor("h") + pd.Timedelta(hours=hour)), np.nan)
                    baseline = [lookup.get((row.stadium_id, gh, t + pd.Timedelta(hours=hour)), np.nan) for t in ctrl]
                    baseline = [v for v in baseline if pd.notna(v)]
                    if pd.notna(speed) and len(baseline) >= 3:
                        pairs.append((speed, np.median(baseline)))
            expected = effects[(effects.match_id == row.match_id) & (effects.window == window)].iloc[0]
            means = np.mean(pairs, axis=0)
            if len(pairs) != expected.n_cell_hours or not np.allclose(means, [expected.match_speed, expected.baseline], atol=1e-9):
                raise ValueError(f"Independent raw check failed: {row.match_id} {window}")
    return {"sample_match_ids": chosen.tolist(), "independent_match_window_checks": len(chosen) * 3}


def hourly_summary(hourly, main_ids, n_boot, rng):
    data = hourly[(hourly.ring_group == "r01") & hourly.match_id.isin(main_ids)].copy()
    rel = list(range(-6, 7))
    wide = data.pivot(index="match_id", columns="rel_hour", values="diff_kmh").reindex(index=sorted(main_ids), columns=rel)
    ci = bootstrap_medians(wide.to_numpy(), n_boot, rng)
    stats = data.groupby("rel_hour").agg(n_matches=("match_id", "nunique"),
                                        match_speed_median=("match_speed", "median"),
                                        baseline_median=("baseline", "median"), diff_median=("diff_kmh", "median")).reindex(rel)
    stats["ci_low"], stats["ci_high"] = ci
    return stats.reset_index()


def plot_results(primary, hourly):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False})
    blue, orange = "#245C8A", "#B56A1A"
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    for ax, metric, unit in zip(axes, METRICS, ("km/sa", "%")):
        s = primary[primary.metric == metric].set_index("window").reindex(WINDOWS)
        y = np.array([2, 1, 0])
        ax.errorbar(s['median'], y, xerr=[s['median'] - s.ci_low, s.ci_high - s['median']],
                    fmt="o", color=blue, capsize=4, linewidth=1.7)
        ax.axvline(0, color="#555555", linestyle="--", linewidth=1)
        ax.set_yticks(y, [LABELS[w] for w in WINDOWS])
        ax.set_xlabel(f"Maç günü − kontrol baz çizgisi ({unit})")
        ax.set_ylim(-.6, 2.6)
        ax.grid(axis="x", alpha=.18)
    fig.suptitle("Maç günü hız farkı: halka 0–1")
    sample_size = int(primary.n_matches.min())
    fig.text(.5, .015, f"{sample_size} maç; medyan ve %95 maç bootstrap güven aralığı. Aralıklar ayrı ayrı hesaplandı.", ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .05, 1, .93))
    for ext in ("png", "pdf"):
        fig.savefig(FIGURES / f"h1_window_effects.{ext}", dpi=240, bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    axes[0].plot(hourly.rel_hour, hourly.match_speed_median, color=blue, marker="o", label="Maç günü (medyan)")
    axes[0].plot(hourly.rel_hour, hourly.baseline_median, color=orange, linestyle="--", marker="s", label="Kontrol baz çizgisi (medyan)")
    axes[0].set_ylabel("Hız (km/sa)")
    axes[0].legend(loc="best", frameon=False)
    axes[1].plot(hourly.rel_hour, hourly.diff_median, color=blue, marker="o")
    axes[1].fill_between(hourly.rel_hour, hourly.ci_low, hourly.ci_high, color=blue, alpha=.18)
    axes[1].axhline(0, color="#555555", linestyle="--", linewidth=1)
    axes[1].set_ylabel("Eşleşmiş hız farkı (km/sa)")
    axes[1].set_xlabel("Başlama saatine göre saat kutusu (rel_hour; 0 = başlama saatini içeren kutu)")
    axes[1].set_xticks(range(-6, 7))
    for ax in axes:
        ax.axvspan(-3.5, 3.5, color=blue, alpha=.035)
        ax.axvline(0, color="#555555", linestyle=":", linewidth=1)
        ax.grid(alpha=.15)
    fig.suptitle("Maç çevresindeki saatlik hız eğrileri: halka 0–1")
    fig.text(.5, .012, f"Saat başına n={int(hourly.n_matches.min())}–{int(hourly.n_matches.max())} maç. Alt bant: noktasal %95 bootstrap GA.", ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .045, 1, .95))
    for ext in ("png", "pdf"):
        fig.savefig(FIGURES / f"h1_hourly_curves.{ext}", dpi=240, bbox_inches="tight")
    plt.close(fig)


def markdown_table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
                     + ["| " + " | ".join(map(str, row)) + " |" for row in rows])


def write_report(primary, placebo, sensitivity, by_stadium, quality, metadata):
    sample_size = int(primary.n_matches.min())
    rows = [[r.metric, LABELS[r.window], r.n_matches, f"{r.median:.2f}",
             f"[{r.ci_low:.2f}, {r.ci_high:.2f}]", f"{r.p_raw:.4g}", f"{r.p_holm_metric:.4g}"]
            for r in primary.itertuples(index=False)]
    fake_rows = [[r.scenario, LABELS[r.window], r.n_matches, f"{r.median:.2f}",
                  f"[{r.ci_low:.2f}, {r.ci_high:.2f}]", f"{r.p_holm_metric:.4g}"]
                 for r in placebo[placebo.metric == "diff_kmh"].itertuples(index=False)]
    sensitivity_rows = [[r.scenario, LABELS[r.window], r.n_matches, f"{r.median:.2f}",
                         f"[{r.ci_low:.2f}, {r.ci_high:.2f}]", f"{r.p_holm_metric:.4g}"]
                        for r in sensitivity[sensitivity.metric == "diff_kmh"].itertuples(index=False)]
    cluster_rows = [[LABELS[r.window], r.n_match_dates,
                     f"[{r.date_cluster_ci_low:.2f}, {r.date_cluster_ci_high:.2f}]"]
                    for r in primary[primary.metric == "diff_kmh"].itertuples(index=False)]
    sig = primary[(primary.metric == "diff_kmh") & (primary.p_holm_metric < .05)]
    fake_sig = placebo[(placebo.metric == "diff_kmh") & (placebo.p_holm_metric < .05)]
    lines = ["# H1 ve placebo analiz sonuçları — Emre / 08.11.2026", "",
             "## H1: önceden belirlenen ana test", "",
             f"H1 örneklemi `ring_group == 'r01'` ve `eligible_h1 == 1`: her pencerede {sample_size} maç. Negatif fark maç günü daha düşük hız demektir. Baseline her hücre × göreli saat için en az üç kontrol değerinin medyanıdır; eşleşmiş hücre-saatler maç düzeyine ortalanır.", "",
             markdown_table(["Ölçü", "Pencere", "n", "Medyan", "%95 bootstrap GA", "Ham p", "Holm p (3 test)"], rows), "",
             f"Ana km/sa ailesinde Holm sonrası p<0,05 olan pencere sayısı: {len(sig)}/3. Bu gözlemsel karşılaştırma tek başına nedensellik kanıtı değildir.", "",
             "Basit yorum: kontrol günleri maçın olmadığı benzer günlerdir; baseline bu günlerden hesaplanan karşılaştırma hızıdır. Medyan, maç farkları sıralandığında ortadaki değerdir. Holm, üç pencereyi test ederken yanlış alarm olasılığını denetler. Bootstrap, maçları tekrar seçerek medyanın belirsizliğini hesaplar. En büyük medyan düşüş maç sonrasındadır; bu, pencereler arası farkın ayrıca test edildiği anlamına gelmez.", "",
             "`diff_kmh` üç penceresi tek birincil ailedir. H1 yönü düşük hız olduğu için Wilcoxon alternatifi `less` olarak sabitlendi. `diff_pct` üç testi destekleyici ayrı ailedir. Her iki ölçünün altı testi birlikte düzeltilmiş p değerleri de CSV'de bulunur; destekleyici sonuçlar ek bir birincil hipotez diye sunulmaz.", "",
             "## Yöntem ve belirsizlik", "",
             f"Wilcoxon: `zero_method='wilcox'`, `method='auto'`, süreklilik düzeltmesi yok. Yalnızca sıralamada farklar 10 ondalığa yuvarlanır. Sıfır fark sayısı tabloda kaydedilir. {metadata['n_bootstrap']:,} bootstrap tekrarı; tohum {metadata['seed']}; yeniden örnekleme birimi maçtır. Medyan için yüzdelik %95 aralıklar kullanılır; bunlar eşzamanlı/multiplicity düzeltilmiş aralıklar değildir.", "",
             "Wilcoxon fark dağılımının sıfır çevresindeki simetrisini sınar; keyfi dağılımlarda doğrudan medyan=0 testi diye yorumlanmaz. Maçlar aynı takvim gününü veya kontrol verilerini paylaşabilir. Aynı gün maçlarını birlikte yeniden örnekleyen tarih kümesi bootstrap aralıkları `h1_tests.csv` içinde duyarlılık olarak verildi. Bunlar kontrol günlerinin tekrar kullanımından doğan tüm bağımlılığı gidermez; Wilcoxon p değerleri bağımsızlık varsayımına bağlıdır. Bootstrap da eşleştirilmiş baseline'ları sabit tutar.", "",
             "[SciPy Wilcoxon yöntemi](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.wilcoxon.html) ve [Holm uygulaması](https://www.statsmodels.org/stable/generated/statsmodels.stats.multitest.multipletests.html).", "",
             "## Kalite ve duyarlılık", "",
             f"{sample_size} × 3 pencere satırının {quality['low_support_rows']} tanesinde eşleşmiş r01 hücre-saat kapsamı %80'in altında; en düşük oran %{quality['minimum_support'] * 100:.1f}. Ana örneklem rehberdeki tüm-panel pencere kuralına sadık kalır. `paired_support80` duyarlılığı bu satırları çıkarır. `include_overlap`, geçerli ortak gün maçlarını geri alır. Bunlar `h1_sensitivity.csv` içinde ayrı adlandırılmıştır.", "",
             markdown_table(["Sağlamlık örneklemi", "Pencere", "n", "Medyan km/sa", "%95 GA", "Holm p (3 test)"], sensitivity_rows), "",
             "Aynı maç gününü paylaşan maçlar birlikte yeniden örneklendiğinde elde edilen km/sa aralıkları:", "",
             markdown_table(["Pencere", "Benzersiz maç tarihi", "Tarih kümesi bootstrap %95 GA"], cluster_rows), "",
             markdown_table(["Stadyum", "n (her pencere)", "pre medyan km/sa", "during", "post"],
                            [[sid, int(by_stadium.loc[(sid, 'pre'), 'n_matches']), *[f"{by_stadium.loc[(sid, w), 'median']:.2f}" for w in WINDOWS]] for sid in sorted(by_stadium.index.get_level_values(0).unique())]), "",
             "Stadyum tablosu betimseldir; stadyumlar arası farkın istatistiksel testi değildir. Sonuç her stadyumda aynı değildir: IBFK medyanları pozitiftir. BJK'nın halka 0 hücresinde veri bulunmadığından r01 sonucu yalnızca halka 1 hücrelerine dayanır.", "",
             "## Saatlik eğriler", "", "![Pencere etkileri](figures/h1_window_effects.png)", "",
             "![Saatlik eğriler](figures/h1_hourly_curves.png)", "",
             "Saatlik bantlar noktasal güven aralıklarıdır; saat saat yeni hipotez testleri yapılmadı. Üst paneldeki iki medyanın farkı, alt paneldeki maç başına farkların medyanına eşit olmak zorunda değildir.", "",
             "−6…−4 saatlerinde de betimsel hız farkı negatiftir. Bu, erken maç hareketliliğini veya eşleşmeyen gün koşullarını yansıtabilir; bu analiz ikisini ayıramaz. Paralel eğilim varsayımının doğrulandığı söylenmez.", "",
             "## ±24 saat placebo", "",
             "Kickoff ve `date` birlikte ±24 saat kaydırıldı. Aynı hafta gününü koruyan ±1–4 haftalık kontroller yeniden seçildi. Gerçek maç günleri listesi kaydırılmadı. Sahte pencerenin dokunduğu tarihte beş hedef stadyumdan birinde gerçek maç, tatil/arife veya takvim dışı gün varsa sahte olay çıkarıldı. Maç ve kontrol kapsamı, kısıtlama eşleşmesi ve minimum üç kontrol yeniden uygulandı. Bu muhafazakâr seçim placebo örneklemini azaltır.", "",
             "Farkın iki yönde de sıfırdan ayrılması uyarı olduğundan placebo Wilcoxon alternatifi `two-sided` seçildi. İki kaydırma × üç pencere birlikte altı testlik aile oluşturur; yüzde ölçüsü ayrı destekleyici ailedir. On iki testin tamamına göre Holm da çıktı tablosundadır.", "",
             markdown_table(["Sahte olay", "Pencere", "n", "Medyan km/sa", "%95 GA", "Holm p (6 test)"], fake_rows), "",
             f"Placebo km/sa ailesinde Holm sonrası p<0,05 olan karşılaştırma: {len(fake_sig)}/6. Anlamlılık bulunmaması sıfır etki veya yöntemin doğruluğunun kanıtı değildir; örneklem ve aralıklarla birlikte okunmalıdır. Anlamlı bir placebo sonucu varsa ana etkinin yorumu sınırlandırılır; sonuç saklanmaz.", "",
             "`placebo_audit.csv` tüm dışlamaları kaydeder. `placebo_common_sample.csv`, her kaydırmada kalan aynı maç kimlikleri üzerindeki gerçek ve sahte sonuçları verir; farklı örneklem büyüklükleri doğrudan etki farkı diye yorumlanmaz.", "",
             "## Kısıtlama kaynakları", "",
             "İlçe özetleri yerine İçişleri genelgelerinin asıl metinleri veya resmi açıklamalarına geçildi. Bazı genelge PDF'leri üniversite, MEB okulu veya meslek odası sunucusundaki kopyalardır; hepsinin İçişleri alan adında olduğu iddia edilmez. `curfews.csv` içindeki 151 aralığın başlangıç, bitiş ve kapsam değerleri değişmedi; toplam 2.778 saat aynıdır. Kaynak dökümü: [CALENDAR_SOURCES.md](../docs/CALENDAR_SOURCES.md).", "",
             "## Yeniden üretim", "", "```powershell", ".\\.venv\\Scripts\\python.exe src/analyze_h1.py", ".\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v", "```", "",
             "Sayısal sonuçlar `data/processed/h1_*.csv`, `placebo_*.csv`; girdi SHA-256 değerleri, paket sürümleri ve yöntem seçenekleri `h1_analysis_manifest.json` dosyasında. Beş rastgele maçın 15 pencere hesabı ham hücre verisinden bağımsız döngüyle karşılaştırıldı. Grafiklerin PNG ve PDF sürümleri `reports/figures/` içinde.", ""]
    (REPORTS / "H1_ANALIZ_RAPORU.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-bootstrap", type=int, default=10000)
    args = parser.parse_args()
    if args.n_bootstrap < 1000:
        parser.error("Use at least 1000 bootstrap repetitions")
    rng = np.random.default_rng(SEED)
    effects = pd.read_csv(PROCESSED / "match_effects.csv", dtype={"match_id": str}, parse_dates=["kickoff_local"])
    hourly = pd.read_csv(PROCESSED / "match_effects_hourly.csv", dtype={"match_id": str}, parse_dates=["kickoff_local"])
    if effects.duplicated(["match_id", "window", "ring_group"]).any():
        raise ValueError("Duplicated match-window-ring rows")
    if not np.isfinite(effects[list(METRICS) + ["match_speed", "baseline"]].to_numpy()).all() or (effects.baseline <= 0).any():
        raise ValueError("Non-finite effects or non-positive baseline")
    if not np.allclose(effects.diff_kmh, effects.match_speed - effects.baseline) or not np.allclose(effects.diff_pct, 100 * (effects.match_speed / effects.baseline - 1)):
        raise ValueError("Provided differences disagree with their matched speeds")
    r01 = effects[effects.ring_group == "r01"].copy()
    main_effects = r01[r01.eligible_h1 == 1].copy()
    audit = pd.read_csv(INTERIM / "control_days_audit.csv", dtype={"match_id": str})
    ids = set(audit.loc[audit.eligible_h1 == 1, "match_id"])
    for window in WINDOWS:
        if set(main_effects.loc[main_effects.window == window, "match_id"]) != ids:
            raise ValueError(f"H1 sample mismatch in {window}")
    tc = pd.read_parquet(INTERIM / "traffic_cells.parquet")
    panel = pd.read_csv(INTERIM / "cell_panel.csv")
    matches = load_matches()
    controls = pd.read_csv(INTERIM / "control_days.csv", dtype={"match_id": str})
    quality = independent_checks(tc, panel, matches, controls, main_effects)
    panel_r01 = panel[panel.in_panel & (panel.ring <= 1)].groupby("stadium_id").size()
    support = main_effects.n_cell_hours / (main_effects.stadium_id.map(panel_r01) * main_effects.window.map({"pre": 3, "during": 2, "post": 2}))
    quality.update(low_support_rows=int((support < .8).sum()), minimum_support=float(support.min()))
    primary = summarize(main_effects, "h1_primary", args.n_bootstrap, rng, date_cluster=True)
    primary.to_csv(PROCESSED / "h1_tests.csv", index=False)
    sensitivity = pd.concat([summarize(main_effects.loc[support >= .8], "paired_support80", args.n_bootstrap, rng),
                             summarize(r01, "include_overlap", args.n_bootstrap, rng)], ignore_index=True)
    sensitivity.to_csv(PROCESSED / "h1_sensitivity.csv", index=False)
    by_stadium = main_effects.groupby(["stadium_id", "window"]).agg(
        n_matches=("match_id", "nunique"), median=("diff_kmh", "median"), median_pct=("diff_pct", "median"))
    by_stadium.to_csv(PROCESSED / "h1_by_stadium.csv")
    curve = hourly_summary(hourly, ids, args.n_bootstrap, rng)
    curve.to_csv(PROCESSED / "h1_hourly_summary.csv", index=False)
    calendar = pd.read_csv(INTERIM / "calendar.csv")
    with (INTERIM / "curfews.csv").open(encoding="utf-8", newline="") as file:
        curfews = list(csv.DictReader(file))
    fake, fake_audit, fake_links = placebo_effects(tc, panel, matches, ids,
        pd.read_parquet(INTERIM / "stadium_hourly.parquet"), calendar, curfews)
    fake.to_csv(PROCESSED / "placebo_effects.csv", index=False)
    fake_audit.to_csv(PROCESSED / "placebo_audit.csv", index=False)
    fake_links.to_csv(PROCESSED / "placebo_control_days.csv", index=False)
    placebo = pd.concat([summarize(g, name, args.n_bootstrap, rng, alternative="two-sided")
                         for name, g in fake.groupby("scenario", sort=True)], ignore_index=True)
    placebo = correct_tests(placebo)
    placebo.to_csv(PROCESSED / "placebo_tests.csv", index=False)
    common = []
    for name, g in fake.groupby("scenario", sort=True):
        complete = set(g.groupby("match_id").window.nunique().loc[lambda s: s == 3].index) & ids
        common.extend([summarize(main_effects[main_effects.match_id.isin(complete)], "real_on_" + name, args.n_bootstrap, rng),
                       summarize(g[g.match_id.isin(complete)], name, args.n_bootstrap, rng, alternative="two-sided")])
    pd.concat(common, ignore_index=True).to_csv(PROCESSED / "placebo_common_sample.csv", index=False)
    metadata = {"seed": SEED, "n_bootstrap": args.n_bootstrap, "bootstrap_method": "percentile; match rows",
                "primary_alternative": "less", "placebo_alternative": "two-sided", "rank_decimals": 10,
                "wilcoxon_method": "auto", "zero_method": "wilcox", "versions": {"numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__, "statsmodels": statsmodels.__version__, "matplotlib": matplotlib.__version__},
                "git_head_at_run": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "input_checks": quality, "source_sha256": {}}
    for file in [PROCESSED / "match_effects.csv", PROCESSED / "match_effects_hourly.csv", INTERIM / "traffic_cells.parquet",
                 INTERIM / "cell_panel.csv", INTERIM / "matches.csv", INTERIM / "control_days.csv", INTERIM / "calendar.csv",
                 INTERIM / "curfews.csv", INTERIM / "stadium_hourly.parquet", INTERIM / "control_days_audit.csv",
                 ROOT / "src/build_dataset.py", ROOT / "src/control_days.py", Path(__file__).resolve(), ROOT / "requirements-lock.txt"]:
        metadata["source_sha256"][str(file.relative_to(ROOT))] = hashlib.sha256(file.read_bytes()).hexdigest()
    (PROCESSED / "h1_analysis_manifest.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    plot_results(primary, curve)
    write_report(primary, placebo, sensitivity, by_stadium, quality, metadata)
    print(primary[["metric", "window", "n_matches", "median", "ci_low", "ci_high", "p_holm_metric"]].to_string(index=False), flush=True)
    print(placebo[["scenario", "metric", "window", "n_matches", "median", "p_holm_metric"]].to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
