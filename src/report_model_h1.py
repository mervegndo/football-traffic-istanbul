"""model_h1.py sonuçlarından şekilleri ve reports/MODEL_H1_RAPORU.md dosyasını üretir.

Tek başına da çalışır (model_h1.py'yi tekrar koşmadan, CSV'lerden):  python src/report_model_h1.py
"""
from __future__ import annotations

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from build_dataset import PROCESSED, ROOT

REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
WINDOWS = ("pre", "during", "post")
WLAB = {"pre": "Maç öncesi (−3..−1)", "during": "Maç sırası (0..+1)", "post": "Maç sonrası (+2..+3)"}
STADIUMS = ("FB", "BJK", "GS", "IBFK", "KAS")
ST_NAME = {"FB": "Kadıköy (FB)", "BJK": "Beşiktaş (BJK)", "GS": "Seyrantepe (GS)",
           "IBFK": "Başakşehir (IBFK)", "KAS": "Kasımpaşa (KAS)"}
SCEN = {
    "M0_no_covariates": "M0: kontrol değişkeni yok",
    "M1_main": "M1: ana model",
    "R_unweighted": "Ağırlıksız (hücre-saat eşit)",
    "R_cluster_month": "SE aya göre kümelenmiş",
    "R_drop_2020_21": "2020-21 sezonu hariç",
    "R_keep_event_controls": "Etkinlikli kontrol günleri dahil",
    "R_include_overlap": "Ortak gün maçları dahil",
    "R_controls_2weeks": "Kontrol ±1-2 hafta",
    "R_ring2_spillover": "Halka 2 (dış halka)",
    "placebo_minus24": "Placebo −24 saat",
    "placebo_plus24": "Placebo +24 saat",
    "away_match": "Deplasman testi",
}
FALSIFICATION = {"placebo_minus24", "placebo_plus24", "away_match"}
MOD = {"band_early": "Başlama 13-17", "band_late": "Başlama 20+", "weekend": "Hafta sonu", "is_derby": "Derbi",
       "no_fans": "Seyircisiz (2020-21)", "st_BJK": "Stadyum BJK", "st_GS": "Stadyum GS",
       "st_IBFK": "Stadyum IBFK", "st_KAS": "Stadyum KAS"}

# Renkler: dataviz referans paleti (açık tema), kategorik 1-2 ve metin tonları
BLUE, ORANGE, INK, INK2, GRID, SURFACE = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"


def style():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                         "xtick.color": INK2, "ytick.color": INK2, "figure.facecolor": SURFACE,
                         "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE})


def save(fig, name):
    FIGURES.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(FIGURES / f"{name}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_event_study(es):
    a = es[es.stadium_id == "ALL"].sort_values("rel_hour")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for lo, hi in ((-3.5, -0.5), (-0.5, 1.5), (1.5, 3.5)):
        ax.axvspan(lo, hi, color=BLUE, alpha=.05, lw=0)
    ax.axhline(0, color=INK2, lw=1, ls="--")
    ax.fill_between(a.rel_hour, a.effect_pct_low, a.effect_pct_high, color=BLUE, alpha=.18, lw=0)
    ax.plot(a.rel_hour, a.effect_pct, color=BLUE, lw=2, marker="o", ms=6)
    for xv in (-0.5, 1.5):
        ax.axvline(xv, color=GRID, lw=1)
    for x0, lab in ((-2, "öncesi"), (0.5, "sırası"), (2.5, "sonrası")):
        ax.text(x0, ax.get_ylim()[1], lab, ha="center", va="top", color=INK2, fontsize=9)
    ax.set_xticks(range(-6, 7))
    ax.set_xlabel("Başlama saatine göre saat (rel_hour; 0 = başlama saatini içeren saat)")
    ax.set_ylabel("Maç günü hız farkı (%)")
    ax.set_title("M1 olay çalışması: halka 0-1, saat başına etki ve %95 GA", loc="left", color=INK)
    ax.grid(axis="y", color=GRID, lw=.8)
    save(fig, "model_event_study")

    fig, axes = plt.subplots(1, 5, figsize=(13, 3.2), sharey=True)
    for ax, s in zip(axes, STADIUMS):
        d = es[es.stadium_id == s].sort_values("rel_hour")
        ax.axhline(0, color=INK2, lw=1, ls="--")
        ax.fill_between(d.rel_hour, d.effect_pct_low, d.effect_pct_high, color=BLUE, alpha=.18, lw=0)
        ax.plot(d.rel_hour, d.effect_pct, color=BLUE, lw=2, marker="o", ms=4)
        ax.set_title(ST_NAME[s], fontsize=10, color=INK)
        ax.set_xticks([-6, -3, 0, 3, 6])
        ax.grid(axis="y", color=GRID, lw=.8)
    axes[0].set_ylabel("Hız farkı (%)")
    fig.supxlabel("rel_hour", fontsize=9, color=INK2)
    save(fig, "model_event_study_stadium")


def fig_robustness(res):
    order = [s for s in SCEN if s in set(res.scenario)]
    r = res[res.scenario.isin(order) & res.effect_pct.notna()]
    fig, axes = plt.subplots(1, 3, figsize=(13, 0.42 * len(order) + 1.4), sharey=True)
    y = np.arange(len(order))[::-1]
    for ax, w in zip(axes, WINDOWS):
        d = r[r.window == w].set_index("scenario").reindex(order)
        for kind, color, lab in ((False, BLUE, "Model / sağlamlık"), (True, ORANGE, "Yanlışlama testi (≈0 beklenir)")):
            mask = np.array([(s in FALSIFICATION) == kind for s in order])
            ax.errorbar(d.effect_pct[mask], y[mask],
                        xerr=[(d.effect_pct - d.effect_pct_low)[mask], (d.effect_pct_high - d.effect_pct)[mask]],
                        fmt="o", color=color, ms=6, capsize=3, lw=1.5, label=lab)
        ax.axvline(0, color=INK2, lw=1, ls="--")
        ax.set_title(WLAB[w], color=INK, fontsize=10)
        ax.grid(axis="x", color=GRID, lw=.8)
        ax.set_xlabel("Hız farkı (%) ve %95 GA")
    axes[0].set_yticks(y, [SCEN[s] for s in order])
    axes[0].legend(loc="lower left", frameon=False, fontsize=8)
    save(fig, "model_robustness")


def fig_stadium(st, away):
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6), sharey=True)
    y = np.arange(len(STADIUMS))[::-1]
    for ax, w in zip(axes, WINDOWS):
        for df, color, lab, off in ((st, BLUE, "İç saha maçı", .12), (away, ORANGE, "Takım deplasmanda", -.12)):
            if df is None:
                continue
            d = df[df.window == w].set_index("stadium_id").reindex(STADIUMS)
            ax.errorbar(d.effect_pct, y + off, xerr=[d.effect_pct - d.effect_pct_low, d.effect_pct_high - d.effect_pct],
                        fmt="o", color=color, ms=6, capsize=3, lw=1.5, label=lab)
        ax.axvline(0, color=INK2, lw=1, ls="--")
        ax.set_title(WLAB[w], color=INK, fontsize=10)
        ax.grid(axis="x", color=GRID, lw=.8)
        ax.set_xlabel("Hız farkı (%)")
    axes[0].set_yticks(y, [ST_NAME[s] for s in STADIUMS])
    axes[0].legend(loc="lower left", frameon=False, fontsize=8)
    save(fig, "model_stadium")


def make_figures(res, es, st, het, away=None):
    style()
    fig_event_study(es)
    fig_robustness(res)
    fig_stadium(st, away)


# --------------------------------------------------------------------------- rapor
def fmt_p(p):
    return "<0,0001" if p < 1e-4 else f"{p:.4f}".replace(".", ",")


def n(x, d=2):
    return f"{x:.{d}f}".replace(".", ",")


def table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
                     + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def write_report(res, cov, es, es_info, st, het, manifest, away_st=None):
    m1 = res[res.scenario == "M1_main"].set_index("window").reindex(WINDOWS)
    m0 = res[res.scenario == "M0_no_covariates"].set_index("window").reindex(WINDOWS)
    kmh = res[res.scenario == "M1_kmh_scale"].set_index("window").reindex(WINDOWS)
    ph1 = manifest["phase1_r01"]
    n_m = int(m1.n_matches.iloc[0])
    sig = int((m1.p_holm < .05).sum())
    fals = res[res.scenario.isin(FALSIFICATION)]
    fals_sig = int((fals.p_holm < .05).sum())
    a = es[es.stadium_id == "ALL"].set_index("rel_hour")
    lead = es[es.rel_hour.isin([-6, -5, -4]) & (es.stadium_id != "ALL")].groupby("stadium_id").effect_pct.mean()

    main_rows = [[WLAB[w], n_m, f"{n(m1.loc[w, 'effect_pct'])} %",
                  f"[{n(m1.loc[w, 'effect_pct_low'])}; {n(m1.loc[w, 'effect_pct_high'])}]",
                  f"{n(kmh.loc[w, 'coef'])} km/s", fmt_p(m1.loc[w, 'p_holm']),
                  f"{n(m0.loc[w, 'effect_pct'])} %",
                  f"{n(ph1['median_pct'][w])} % / {n(ph1['mean_pct'][w])} %"] for w in WINDOWS]
    cov_rows = [[r.label, n(100 * r.coef, 2), f"[{n(100 * r.ci_low, 2)}; {n(100 * r.ci_high, 2)}]", fmt_p(r.p_two_sided)]
                for r in cov[~cov.dropped.astype(bool)].itertuples()]
    dropped = list(cov.loc[cov.dropped.astype(bool), "label"])
    es_rows = [[k, n(a.loc[k, "effect_pct"]), f"[{n(a.loc[k, 'effect_pct_low'])}; {n(a.loc[k, 'effect_pct_high'])}]"]
               for k in range(-6, 7)]
    st_rows = []
    for s in STADIUMS:
        d = st[st.stadium_id == s].set_index("window")
        st_rows.append([ST_NAME[s], int(d.n_matches.iloc[0])] +
                       [f"{n(d.loc[w, 'effect_pct'], 1)} [{n(d.loc[w, 'effect_pct_low'], 1)}; {n(d.loc[w, 'effect_pct_high'], 1)}]"
                        for w in WINDOWS] + [n(lead.get(s, np.nan), 1)])
    h = het[het.moderator != "(referans maç)"]
    het_rows = []
    for mod in MOD:
        cells = []
        for w in WINDOWS:
            r = h[(h.moderator == mod) & (h.window == w)].iloc[0]
            star = " *" if r.q_bh_fdr < .05 else ""
            cells.append(f"{n(r.diff_pct_points, 1)} (q={n(r.q_bh_fdr, 3)}){star}")
        het_rows.append([MOD[mod]] + cells)
    ref = het[het.moderator == "(referans maç)"].set_index("window")

    def het_post(mod):   # maç sonrası penceresinde referansa göre yüzde puan farkı
        return h[(h.moderator == mod) & (h.window == "post")].diff_pct_points.iloc[0]

    def het_q(mod):
        return h[(h.moderator == mod) & (h.window == "post")].q_bh_fdr.iloc[0]
    rob_rows = []
    for s, lab in SCEN.items():
        d = res[res.scenario == s].set_index("window")
        if d.empty:
            continue
        rob_rows.append([lab, int(d.n_matches.iloc[0])] +
                        [f"{n(d.loc[w, 'effect_pct'])} [{n(d.loc[w, 'effect_pct_low'])}; {n(d.loc[w, 'effect_pct_high'])}]"
                         for w in WINDOWS] + [", ".join(fmt_p(d.loc[w, 'p_holm']) for w in WINDOWS)])
    away_rows = []
    if away_st is not None:
        for s in STADIUMS:
            d = away_st[away_st.stadium_id == s].set_index("window")
            away_rows.append([ST_NAME[s], int(d.n_matches.iloc[0])] +
                             [f"{n(d.loc[w, 'effect_pct'], 1)} [{n(d.loc[w, 'effect_pct_low'], 1)}; {n(d.loc[w, 'effect_pct_high'], 1)}]"
                              for w in WINDOWS])
    cv = cov.set_index("term")

    L = [
        "# H1 regresyon modeli: maç günü hız etkisi (final aşaması taslağı)", "",
        "Bu dosya `python src/model_h1.py` ile otomatik üretilir. Sayılar her çalıştırmada CSV'lerden yeniden yazılır; "
        "yorum cümleleri sayılara bakılarak yazıldı, veri değişirse kontrol edin. Kodun sade anlatımı: "
        "[docs/KOD_ACIKLAMA_model_h1.md](../docs/KOD_ACIKLAMA_model_h1.md).", "",
        "## 1. Kısa özet", "",
        f"- **H1 desteklendi.** Hava, Ramazan/iftar, okul tatili ve tatil etkileri düzeltildikten sonra da maç günü "
        f"halka 0-1 hızları kontrol günlerinden düşük: maç öncesi {n(m1.loc['pre', 'effect_pct'], 1)} %, maç sırası "
        f"{n(m1.loc['during', 'effect_pct'], 1)} %, maç sonrası {n(m1.loc['post', 'effect_pct'], 1)} % "
        f"({n_m} maç; Holm sonrası {sig}/3 pencere p<0,05).",
        f"- Kontrol değişkenleri etkiyi neredeyse hiç değiştirmiyor (M0 ile M1 arasındaki fark ≤ "
        f"{n(float((m1.effect_pct - m0.effect_pct).abs().max()), 2)} puan). Yani Faz 1'deki eşleştirme (aynı hafta günü, "
        "aynı saat, ±1-4 hafta) zaten bu etkenleri büyük ölçüde dengelemiş.",
        f"- Yanlışlama testleri temiz: ±24 saat placebo ve deplasman testinde 9 karşılaştırmanın {fals_sig} tanesi Holm "
        "sonrası anlamlı. Etkiler sıfıra yakın ve hepsi ±1,5 %'in içinde.",
        "- Etki stadyuma göre çok farklı: Kadıköy ve Seyrantepe'de büyük, Beşiktaş'ta maç sonrası belirgin, "
        "Başakşehir (otoyol hücreleri) ve Kasımpaşa'da küçük ya da yok.",
        f"- Dikkat: olay çalışmasında başlamadan 4-6 saat önce de hız düşük (−6, −5, −4 saatleri birlikte sıfır: "
        f"Wald p = {fmt_p(es_info['lead_joint_wald_p'])}). Bu düşüş en çok Kadıköy ve Seyrantepe'de, Başakşehir ve "
        "Kasımpaşa'da yok. Erken gelen taraftar hareketliliğiyle uyumlu, ama ayrıca kanıtlanmış değil (bölüm 6).", "",
        "## 2. Veri ve örneklem", "",
        "- Birim: (maç, gün, hücre, göreli saat). Her maç için maç günü ve o maçın kontrol günleri aynı tabloda. "
        f"Ana model tablosu {manifest['n_rows_main']:_} satır ve {manifest['n_fe_groups']:_} sabit etki grubu ".replace("_", ".")
        + "(maç × hücre × göreli saat) içeriyor.",
        f"- H1 örneklemi Faz 1 ile aynı kuraldan geliyor ({manifest['n_h1_matches']} maç). Yeni olarak aynı stadyumda "
        f"Avrupa/kupa/milli/hazırlık maçı ya da başka bir takımın lig maçı olan **{manifest['event_controls_dropped']} "
        f"kontrol günü** çıkarıldı. Bu yüzden {manifest['n_h1_matches'] - n_m} maçın hiçbir hücre-saatinde 3 kontrol "
        f"değeri kalmadı ve ana model {n_m} maçla kuruldu. Etkinlikli günleri tutan sürüm sağlamlık tablosunda.",
        "- Eşleştirme kuralı Faz 1 ile aynı: bir hücre-saat, maç günü değeri ve en az 3 kontrol günü değeri varsa kullanılır.",
        "- Yeni değişkenler: okul tatili ve Ramazan/iftar (`collect_calendar_faz2.py`, MEB ve Diyanet tarihleri), "
        "etkinlikler (`collect_events.py`, Wikipedia; 159 stadyum etkinliği ve 5 İstanbul Maratonu).", "",
        "## 3. Model", "",
        "```",
        "log(hız)  =  b_pre·MAÇ_pre + b_during·MAÇ_during + b_post·MAÇ_post",
        "           + g1·yağış + g2·sıcaklık + g3·rüzgâr + g4·kar + g5·tatil + g6·okul tatili",
        "           + g7·Ramazan + g8·iftar öncesi saat + g9·iftar saati + g10·şehir etkinliği",
        "           + a[maç × hücre × göreli saat]  +  hata",
        "```", "",
        "- `MAÇ_w` = 1 ise satır maç gününe ve o pencereye ait, kontrol günlerinde 0.",
        "- `a[...]` sabit etkisi: her grup kendi ortalamasıyla karşılaştırılır. Böylece maç günü yalnızca aynı maçın, aynı "
        "hücrenin, aynı saatteki kontrol günleriyle kıyaslanır. Stadyum, sezon, hafta günü, başlama saati, hücrenin "
        "otoyol olması gibi maç boyunca sabit her şey bu terimin içinde kalır.",
        "- `b_w` log farkıdır; yüzdeye çevirmek için 100·(e^b − 1).",
        "- Her maç her pencerede eşit ağırlık alır (KARARLAR: analiz birimi maç). Standart hatalar maça göre kümelenir.",
        "- H1 ailesi üç pencere, tek yönlü test (hız düşer), Holm düzeltmesi.",
        "- Karma (mixed) model kullanılmadı: sadece 5 stadyum var, 5 gruptan rastgele etki varyansı güvenilir tahmin "
        "edilemez. Sabit etki aynı soruyu daha az varsayımla cevaplıyor.", "",
        "## 4. Ana sonuçlar (H1)", "",
        table(["Pencere", "n maç", "M1 etki", "%95 GA", "M1 km/s", "Holm p (tek yönlü)", "M0 etki",
               "Faz 1 medyan / ortalama"], main_rows), "",
        "Faz 1 sütunu, aynı maçların `match_effects.csv` farklarının medyanı ve ortalamasıdır. Regresyon katsayısı "
        "bir ortalamadır; Faz 1'in ana ölçüsü ise medyandı. Büyük stadyumlardaki güçlü düşüşler ortalamayı medyandan "
        "daha negatif yapar, bu yüzden iki sayı birebir aynı olmak zorunda değil. Yön ve büyüklük sırası "
        "(maç sonrası > maç öncesi > maç sırası) aynı.", "",
        "## 5. Kontrol değişkenleri", "",
        "Katsayılar yaklaşık yüzde etkidir (100·b). Bunlar ana sorunun cevabı değil, modelin mantıklı davranıp "
        "davranmadığını gösteren kontrollerdir.", "",
        table(["Değişken", "Etki (%, yaklaşık)", "%95 GA", "p (iki yönlü)"], cov_rows), "",
        (f"Grup içinde hiç değişmediği için çıkarılan değişken: {', '.join(dropped)}." if dropped else ""),
        f"- İftar saatinde yollar belirgin şekilde hızlanıyor ({n(100 * cv.loc['iftar', 'coef'], 1)} %) ve Ramazan "
        f"günleri genel olarak biraz daha hızlı ({n(100 * cv.loc['ramadan', 'coef'], 1)} %). Bu beklenen bir sonuç ve "
        "değişkenin doğru kodlandığını gösteriyor.",
        f"- Yağışın her mm'si hızı yaklaşık {n(100 * cv.loc['precip_mm', 'coef'], 1)} % düşürüyor.",
        "- Okul tatili katsayısı küçük ve belirsiz. Kontrol günleri ±1-4 hafta içinden seçildiği için maç ve kontrol "
        "günlerinin çoğu aynı okul dönemine düşüyor, yani bu değişkenin değiştiği satır az.", "",
        "## 6. Olay çalışması (saat saat etki)", "",
        "![Olay çalışması](figures/model_event_study.png)", "",
        table(["rel_hour", "Etki (%)", "%95 GA"], es_rows), "",
        f"- Etki +4'ten sonra kayboluyor (+5 ve +6 saatleri sıfırdan ayırt edilemiyor). Kontrol günleri maç gecesinin "
        "geç saatlerinde maç gününe benziyor; bu, karşılaştırmanın sistematik olarak kaymadığını destekliyor.",
        f"- −6, −5, −4 saatlerinde de düşüş var ({n(a.loc[-6, 'effect_pct'], 1)}, {n(a.loc[-5, 'effect_pct'], 1)}, "
        f"{n(a.loc[-4, 'effect_pct'], 1)} %). Stadyumlara bakınca (aşağıdaki şekil ve bölüm 7'deki son sütun) bu "
        "düşüş en çok Kadıköy'de, sonra Seyrantepe ve Beşiktaş'ta; Başakşehir ve Kasımpaşa'da yok. Kalabalığı en büyük stadyumlarda "
        "taraftarın saatler önce gelmesiyle (kortej, stat çevresinde toplanma) uyumlu. Eğer sorun kontrol günlerinin "
        "kötü seçilmesi olsaydı tüm stadyumlarda görülmesi beklenirdi. Yine de bunu doğrudan test etmedik; raporda "
        "\"öncü etki\" olarak dürüstçe yazılmalı. KARARLAR'daki açık nokta (FB 22.10.2023'te düşüşün −4'te başlaması) "
        "tüm maçlarda da görülüyor.", "",
        "![Olay çalışması, stadyumlara göre](figures/model_event_study_stadium.png)", "",
        "## 7. Etki hangi koşulda büyük? (M2, keşifsel)", "",
        "### Stadyumlara göre", "",
        table(["Stadyum", "n maç", WLAB["pre"], WLAB["during"], WLAB["post"], "−6..−4 ort. (%)"], st_rows), "",
        "![Stadyum ve deplasman](figures/model_stadium.png)", "",
        "### Etkileşim modeli", "",
        f"Referans maç: Kadıköy (FB), 19:00-19:59 başlama, hafta içi, derbi değil, seyircili. Referans maçın etkisi: "
        f"öncesi {n(ref.loc['pre', 'effect_pct'], 1)} %, sırası {n(ref.loc['during', 'effect_pct'], 1)} %, sonrası "
        f"{n(ref.loc['post', 'effect_pct'], 1)} %. Tablodaki sayılar bu referansa göre yüzde PUAN farkıdır "
        "(pozitif = düşüş daha küçük). q: 27 etkileşim testinin tamamı üzerinde BH-FDR. * = q<0,05.", "",
        table(["Özellik", WLAB["pre"], WLAB["during"], WLAB["post"]], het_rows), "",
        "- Stadyum farkları en güçlü açıklayıcı. Diğer her şey sabitken Başakşehir ve Kasımpaşa'da düşüş referanstan "
        "çok daha küçük, Seyrantepe'de maç sırası ve sonrası daha büyük.",
        "- Seyircisiz 2020-21 sezonunda düşüş belirgin şekilde daha küçük. Bu sezon pandemi kısıtlamalarıyla iç içe "
        "olduğu için nedensel yorum yapılmaz (KARARLAR); \"seyirci yokken etki zayıflıyor\" ile tutarlı bir betimlemedir.",
        "- Başlama saati bandı, stadyum ve diğer değişkenler sabit tutulunca anlamlı değil (Faz 1 keşifsel bulgusuyla aynı).",
        f"- Maç sonrası penceresinde hafta sonu maçlarında düşüş {n(-het_post('weekend'), 1)} puan daha büyük "
        f"(q={n(het_q('weekend'), 3)}). Derbilerde de daha büyük ({n(-het_post('is_derby'), 1)} puan) ama q="
        f"{n(het_q('is_derby'), 3)}, yani 0,05 sınırının hemen üstünde: \"olası\" diye yazılmalı.", "",
        "## 8. Sağlamlık ve yanlışlama testleri", "",
        "![Sağlamlık](figures/model_robustness.png)", "",
        table(["Senaryo", "n maç", WLAB["pre"], WLAB["during"], WLAB["post"], "Holm p (pre, during, post)"], rob_rows), "",
        "- Ana sonuç bütün sağlamlık senaryolarında aynı yönde ve benzer büyüklükte. En büyük değişiklik 2020-21 "
        "hariç tutulunca (etki büyüyor, çünkü seyircisiz sezon etkiyi zayıflatıyordu) ve ±2 hafta kontrolde "
        "(örneklem küçülüyor, aralıklar genişliyor).",
        "- Halka 2'de (stadyumdan daha uzak hücreler) etki yaklaşık yarıya iniyor: etki stadyuma yaklaştıkça artıyor.",
        "- Placebo: maçlar bir gün kaydırıldığında (Emre'nin Faz 1 kurallarıyla aynı seçim) etki sıfıra yakın. "
        "Testler iki yönlü, Holm ile.",
        "- Deplasman testi (Faz 1'de yapılmamıştı): 5 takım deplasmandayken, maç saatinde kendi stadyumlarının "
        "hücrelerinde aynı model. Stadyumun kendisinde (veya ortak hücreli komşusunda) o gün maç ya da etkinlik "
        "varsa gün kullanılmadı. Etki sıfıra yakın: hız düşüşü takımın kendisinden değil, stadyumdaki maçtan geliyor.", "",
    ]
    if away_rows:
        L += ["Deplasman testi, stadyumlara göre:", "",
              table(["Stadyum", "n deplasman", WLAB["pre"], WLAB["during"], WLAB["post"]], away_rows), ""]
    L += [
        "## 9. Sınırlılıklar", "",
        "- Gözlemsel çalışma: maç günleri rastgele atanmadı. Sabit etkiler ve kontroller bilinen farkları düzeltir, "
        "bilinmeyenleri düzeltemez.",
        "- Kontrol günleri birden fazla maçta tekrar kullanılabiliyor. Maça göre kümelenmiş SE bunu tamamen yakalamaz; "
        "aya göre kümelenmiş sürüm daha geniş aralık veriyor ama sonuç değişmiyor.",
        "- Hava verisi stadyum noktası için tek değer (Open-Meteo, 9-25 km çözünürlük).",
        "- Etkinlik listesi Wikipedia'dan; konserler ve diğer büyük etkinlikler yok. İstanbul Maratonu saatleri yaklaşık.",
        "- Okul tatili tarihleri ulusal MEB takvimi; 2020-21 yılının çoğu uzaktan eğitimdi.",
        "- İftar saati gün batımı formülünden (+7 dk temkin), Diyanet vaktinden birkaç dakika sapabilir; saat kutusu "
        "kullanıldığı için önemsiz.", "",
        "## 10. Yeniden üretim", "",
        "```powershell",
        ".\\.venv\\Scripts\\python.exe src/collect_calendar_faz2.py",
        ".\\.venv\\Scripts\\python.exe src/collect_events.py",
        ".\\.venv\\Scripts\\python.exe src/model_h1.py",
        ".\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v",
        "```", "",
        f"Sürümler ve girdi SHA-256 değerleri: `data/processed/model_h1_manifest.json`. "
        f"Python {manifest['versions']['python']}, pandas {manifest['versions']['pandas']}, "
        f"statsmodels {manifest['versions']['statsmodels']}.", "",
    ]
    (REPORTS / "MODEL_H1_RAPORU.md").write_text("\n".join(L), encoding="utf-8")


def main():
    res = pd.read_csv(PROCESSED / "model_h1_results.csv")
    cov = pd.read_csv(PROCESSED / "model_h1_covariates.csv")
    es = pd.read_csv(PROCESSED / "model_h1_event_study.csv")
    st = pd.read_csv(PROCESSED / "model_h1_stadium.csv")
    het = pd.read_csv(PROCESSED / "model_h1_heterogeneity.csv")
    f = PROCESSED / "model_h1_away_stadium.csv"
    away = pd.read_csv(f) if f.exists() else None
    manifest = json.loads((PROCESSED / "model_h1_manifest.json").read_text(encoding="utf-8"))
    make_figures(res, es, st, het, away)
    write_report(res, cov, es, manifest["event_study"], st, het, manifest, away)
    print("reports/MODEL_H1_RAPORU.md ve reports/figures/model_*.png yazıldı")


if __name__ == "__main__":
    main()
