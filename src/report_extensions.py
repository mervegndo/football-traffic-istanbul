"""model_extensions.py sonuçlarından şekilleri ve reports/EXTENSIONS_RAPORU.md dosyasını üretir.

Tek başına da çalışır (modeli tekrar koşmadan, CSV'lerden):  python src/report_extensions.py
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
from report_model_h1 import (BLUE, GRID, INK, INK2, ORANGE, ST_NAME, STADIUMS, WINDOWS, WLAB,  # noqa: E402
                             save, style)

REPORTS = ROOT / "reports"
AQUA = "#1baf7a"
STADIUM_XY = {"FB": (40.98778, 29.03694), "BJK": (41.03917, 28.99417), "GS": (41.10278, 28.99056),
              "IBFK": (41.12278, 28.80861), "KAS": (41.03278, 28.97250)}
GROUP = {"home_win": "Ev sahibi kazandı", "draw": "Berabere", "home_loss": "Ev sahibi kaybetti"}


def tr(v, nd=1):
    """Türkçe ondalık: -4.75 -> '-4,8'."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    return f"{v:.{nd}f}".replace(".", ",")


def pfmt(p):
    return "<0,0001" if p < 1e-4 else tr(p, 4)


def ci(row, nd=1, pre="effect_pct"):
    return f"{tr(row[pre], nd)} [{tr(row[pre + '_low'], nd)}; {tr(row[pre + '_high'], nd)}]"


# ---------------------------------------------------------------------------
# Şekiller
# ---------------------------------------------------------------------------
def fig_distance(e2, cells):
    bands, per_cell = e2["bands"], e2["per_cell"]
    order = ["<1 km", "1-2 km", "2+ km"]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4), sharey=True)
    for ax, w in zip(axes, WINDOWS):
        d = bands[bands.window == w].set_index("dist_band").reindex(order)
        x = np.arange(len(order))
        ax.bar(x, d.effect_pct, color=BLUE, width=.55)
        ax.errorbar(x, d.effect_pct, yerr=[d.effect_pct - d.effect_pct_low, d.effect_pct_high - d.effect_pct],
                    fmt="none", ecolor=INK2, capsize=3, lw=1)
        ax.axhline(0, color=INK2, lw=1)
        ax.set_xticks(x, [f"{b}\n({int(n)} hücre)" for b, n in zip(order, d.n_cells)], fontsize=8)
        ax.set_title(WLAB[w], color=INK, fontsize=10)
        ax.grid(axis="y", color=GRID, lw=.8)
    axes[0].set_ylabel("Hız farkı (%) ve %95 GA")
    fig.suptitle("Stadyuma uzaklığa göre maç etkisi (otoyol hücreleri hariç, halka 0-2)", x=.01, ha="left",
                 color=INK, fontsize=11)
    save(fig, "ext_distance_bands")

    # Hücre haritası: maç sonrası etkisi
    pc = per_cell[per_cell.window == "post"].copy()
    fig, axes = plt.subplots(1, 5, figsize=(15, 3.6))
    cmap = plt.get_cmap("Blues")
    vmax = 30
    for ax, s in zip(axes, STADIUMS):
        d = pc[pc.stadium_id == s]
        for r in d.itertuples(index=False):
            v = min(max(-r.effect_pct, 0), vmax) / vmax
            ax.add_patch(plt.Rectangle((r.lon - 0.0055, r.lat - 0.00275), 0.011, 0.0055,
                                       facecolor=cmap(0.08 + 0.92 * v), edgecolor="white", lw=1.5,
                                       hatch="///" if r.highway == 1 else None))
        la, lo = STADIUM_XY[s]
        ax.plot(lo, la, marker="*", ms=13, color=ORANGE, mec="white", mew=1)
        if len(d):
            ax.set_xlim(d.lon.min() - .012, d.lon.max() + .012)
            ax.set_ylim(d.lat.min() - .006, d.lat.max() + .006)
        ax.set_aspect(1 / np.cos(np.radians(41)))
        ax.set_xticks([]), ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_title(ST_NAME[s], fontsize=10, color=INK)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(0, vmax))
    cb = fig.colorbar(sm, ax=axes, fraction=.015, pad=.01)
    cb.set_label("Maç sonrası hız düşüşü (%)", color=INK2)
    fig.suptitle("Hücre hücre maç sonrası (+2..+3) hız düşüşü. Yıldız = stadyum, taralı = otoyol hücresi",
                 x=.01, ha="left", color=INK, fontsize=11)
    save(fig, "ext_cell_map")


def fig_attendance(e4_bands):
    if e4_bands is None or not len(e4_bands):
        return
    order = ["<10 bin", "10-30 bin", "30 bin+"]
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4), sharey=True)
    for ax, w in zip(axes, WINDOWS):
        d = e4_bands[e4_bands.window == w].set_index("att_band").reindex(order)
        x = np.arange(len(order))
        ax.bar(x, d.effect_pct, color=BLUE, width=.55)
        ax.errorbar(x, d.effect_pct, yerr=[d.effect_pct - d.effect_pct_low, d.effect_pct_high - d.effect_pct],
                    fmt="none", ecolor=INK2, capsize=3, lw=1)
        ax.axhline(0, color=INK2, lw=1)
        ax.set_xticks(x, [f"{b}\n({int(n)} maç)" for b, n in zip(order, d.n_matches)], fontsize=8)
        ax.set_title(WLAB[w], color=INK, fontsize=10)
        ax.grid(axis="y", color=GRID, lw=.8)
    axes[0].set_ylabel("Hız farkı (%) ve %95 GA")
    fig.suptitle("Seyirci sayısına göre maç etkisi (seyircili maçlar)", x=.01, ha="left", color=INK, fontsize=11)
    save(fig, "ext_attendance_bands")

    # Maç başına Faz 1 etkisi ile seyirci: stadyum stadyum (küçük çoklu)
    f1 = pd.read_csv(PROCESSED / "match_effects.csv", dtype={"match_id": str})
    f1 = f1[(f1.ring_group == "r01") & (f1.window == "post")][["match_id", "diff_pct"]]
    att = pd.read_csv(INTERIM / "attendance.csv", dtype={"match_id": str})
    a = att[att.attendance_source == "wikipedia"].merge(f1, on="match_id")
    fig, axes = plt.subplots(1, 5, figsize=(15, 3.2), sharey=True)
    for ax, s in zip(axes, STADIUMS):
        d = a[a.stadium_id == s]
        ax.axhline(0, color=INK2, lw=1, ls="--")
        ax.scatter(d.attendance / 1000, d.diff_pct, s=22, color=BLUE, edgecolor="white", lw=.8)
        if len(d) >= 5 and d.attendance.std() > 0:
            b = np.polyfit(d.attendance / 1000, d.diff_pct, 1)
            xx = np.linspace(d.attendance.min(), d.attendance.max(), 10) / 1000
            ax.plot(xx, np.polyval(b, xx), color=ORANGE, lw=2)
        ax.set_title(f"{ST_NAME[s]} (n={len(d)})", fontsize=9, color=INK)
        ax.grid(color=GRID, lw=.6)
    axes[0].set_ylabel("Maç sonrası hız farkı (%)")
    fig.supxlabel("Seyirci (bin kişi)", fontsize=9, color=INK2)
    save(fig, "ext_attendance_scatter")


def fig_results(e1, groups):
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.6), gridspec_kw={"width_ratios": [1, 1.2]})
    ax = axes[0]
    g = groups[groups.window == "post"].set_index("group").reindex(list(GROUP))
    y = np.arange(len(GROUP))[::-1]
    ax.errorbar(g.effect_pct, y, xerr=[g.effect_pct - g.effect_pct_low, g.effect_pct_high - g.effect_pct],
                fmt="o", color=BLUE, ms=7, capsize=3)
    ax.set_yticks(y, [f"{GROUP[k]} (n={int(n)})" for k, n in zip(GROUP, g.n_matches)])
    ax.axvline(0, color=INK2, lw=1, ls="--")
    ax.set_xlabel("Maç sonrası hız farkı (%)")
    ax.set_title("Ham: sonuca göre ayrı modeller", color=INK, fontsize=10, loc="left")
    ax.grid(axis="x", color=GRID, lw=.8)

    ax = axes[1]
    t = e1[(e1.model == "E1_fans_only") & e1.moderator.isin(["home_win", "home_loss", "is_derby"])]
    labels = {"home_win": "Kazandı (vs berabere)", "home_loss": "Kaybetti (vs berabere)", "is_derby": "Derbi"}
    y0 = np.arange(3)[::-1]
    for k, (w, color, off) in enumerate(zip(WINDOWS, [AQUA, ORANGE, BLUE], (.22, 0, -.22))):
        d = t[t.window == w].set_index("moderator").reindex(list(labels))
        ax.errorbar(100 * d.coef, y0 + off, xerr=[100 * (d.coef - d.ci_low), 100 * (d.ci_high - d.coef)],
                    fmt="o", color=color, ms=6, capsize=3, label=WLAB[w])
    ax.set_yticks(y0, list(labels.values()))
    ax.axvline(0, color=INK2, lw=1, ls="--")
    ax.set_xlabel("Fark (yüzde puan; negatif = daha fazla yavaşlama)")
    ax.set_title("Düzeltilmiş: stadyum, hafta sonu sabit", color=INK, fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1))
    ax.grid(axis="x", color=GRID, lw=.8)
    save(fig, "ext_result_derby")


def fig_permutation(e3, draws):
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.2))
    for ax, w in zip(axes, WINDOWS):
        d = draws[f"{w}_pct"]
        obs = float(e3.loc[e3.window == w, "effect_pct_obs"].iloc[0])
        ax.hist(d, bins=40, color=BLUE, alpha=.85, edgecolor="white", lw=.5)
        ax.axvline(obs, color=ORANGE, lw=2.5)
        ax.text(obs, ax.get_ylim()[1] * .92, f" gerçek: {tr(obs)} %", color=INK, fontsize=9,
                ha="left" if obs > d.min() else "right")
        ax.set_title(WLAB[w], color=INK, fontsize=10)
        ax.set_xlabel("Etiketler karıştırılınca etki (%)")
        ax.grid(axis="y", color=GRID, lw=.6)
    axes[0].set_ylabel("Permütasyon sayısı")
    fig.suptitle(f"Permütasyon testi: {len(draws)} rastgele 'maç günü' ataması (mavi) ve gerçek etki (turuncu)",
                 x=.01, ha="left", color=INK, fontsize=11)
    save(fig, "ext_permutation")


def make_figures(e1, groups, e2, e3, draws, cells, e4=None, e4_bands=None):
    style()
    fig_distance(e2, cells)
    fig_attendance(e4_bands)
    fig_results(e1, groups)
    fig_permutation(e3, draws)


# ---------------------------------------------------------------------------
# Rapor
# ---------------------------------------------------------------------------
def write_report(e1, groups, counts, e2, e3, cells, info, e4=None, e4_bands=None):
    L = []
    add = L.append
    add("# Ek analizler: mesafe, seyirci, maç sonucu, permütasyon testi\n")
    add("Bu dosya `python src/model_extensions.py` ile otomatik üretilir. Ana model (M1) değişmedi; buradaki analizler "
        "aynı veriyi ve aynı sabit etkili modeli kullanıyor. Sade anlatım: "
        "[docs/KOD_ACIKLAMA_model_extensions.md](../docs/KOD_ACIKLAMA_model_extensions.md). "
        "Hepsi keşifseldir (H1 tek birincil hipotez, KARARLAR.md).\n")

    # --- özet
    sl = e2["slopes"]
    s_post = sl[(sl.model == "E2b_slope_highway") & (sl.window == "post") & (sl.moderator == "dist_km")].iloc[0]
    b = e2["bands"].set_index(["window", "dist_band"])
    add("## 1. Kısa özet\n")
    add(f"- **Mesafe:** Etki stadyuma yaklaştıkça büyüyor. Maç sonrası düşüş 1 km içindeki hücrelerde "
        f"{tr(b.loc[('post', '<1 km'), 'effect_pct'])} %, 1-2 km'de {tr(b.loc[('post', '1-2 km'), 'effect_pct'])} %. "
        f"Stadyumdan her 1 km uzaklaşmada maç sonrası etki {tr(s_post.pct_points_per_km)} puan küçülüyor "
        f"(otoyol hücreleri ayrıca kontrol edilerek; p {pfmt(s_post.p_two_sided)}).")
    if e4 is not None and len(e4):
        a_post = e4[(e4.model == "E4a_within_stadium") & (e4.window == "post")].iloc[0]
        add(f"- **Seyirci (doz-etki):** Aynı stadyumun kendi maçları arasında bile, 10.000 kişi daha kalabalık maçlarda "
            f"maç sonrası hız düşüşü {tr(-a_post.pct_points_per_10k)} puan daha büyük (p {pfmt(a_post.p_two_sided)}; "
            f"{info['e4']['n_matches']} seyircili maç). Etkinin maça gelen kalabalıkla birlikte büyümesi, "
            f"yavaşlamanın gerçekten maçtan kaynaklandığına dair güçlü bir işaret.")
    t = e1[(e1.model == "E1_fans_only")]
    dpost = t[(t.window == "post") & (t.moderator == "is_derby")].iloc[0]
    add(f"- **Maç sonucu:** Stadyum ve hafta sonu sabit tutulunca kazanma/kaybetme maç sonrası trafiği "
        f"anlamlı değiştirmiyor. Ham karşılaştırmadaki 'kazanılan maçlarda daha fazla yavaşlama' görüntüsü, "
        f"büyük takımların evde daha sık kazanmasından geliyor (karıştırıcı). Derbilerde maç sonrası düşüş "
        f"{tr(-100 * dpost.coef)} puan daha büyük (p {pfmt(dpost.p_two_sided)}, BH q {tr(dpost.q_bh_fdr, 3)}): "
        f"'olası' düzeyinde.")
    add(f"- **Permütasyon testi:** {int(e3.n_perm.iloc[0])} rastgele etiketlemede gerçek etki kadar büyük bir düşüş "
        f"hiç çıkmadı (üç pencerede de p = {tr(e3.p_one_sided.max(), 4)}, yani en küçük olası değer). "
        f"Sonuç standart hataya veya normal dağılım varsayımına bağlı değil.\n")

    # --- mesafe
    add("## 2. Mesafeye göre etki (E2)\n")
    add(f"Halka 0, 1 ve 2'deki {info['n_cells']} hücre kullanıldı (ortak BJK-KAS hücreleri her stadyumda ayrı sayılır). "
        f"Uzaklık hücre merkezinden stadyuma (km). {info['n_highway_cells']} hücre otoyol (gece 02-05 medyan hızı > 60 km/s).\n")
    add("### Mesafe bantları (otoyol hücreleri hariç)\n")
    add("| Bant | Hücre | Maç öncesi | Maç sırası | Maç sonrası |")
    add("|---|---|---|---|---|")
    for band in ["<1 km", "1-2 km", "2+ km"]:
        rr = [b.loc[(w, band)] for w in WINDOWS]
        add(f"| {band} | {int(rr[0].n_cells)} | " + " | ".join(ci(r) for r in rr) + " |")
    add("\n![Mesafe bantları](figures/ext_distance_bands.png)\n")
    add("### Km başına eğim\n")
    add("Model: her stadyumun kendi pencere etkisi + ortak bir 'km başına değişim' terimi. Pozitif eğim = uzaklaştıkça "
        "düşüş küçülüyor (yüzde puan / km).\n")
    add("| Model | Terim | Maç öncesi | Maç sırası | Maç sonrası |")
    add("|---|---|---|---|---|")
    for mname, lab in [("E2a_slope", "Sadece mesafe"), ("E2b_slope_highway", "Mesafe + otoyol")]:
        for mod in (["dist_km"] if mname == "E2a_slope" else ["dist_km", "highway"]):
            rr = [sl[(sl.model == mname) & (sl.window == w) & (sl.moderator == mod)].iloc[0] for w in WINDOWS]
            cells_txt = " | ".join(f"{tr(100 * r.coef, 2)} [{tr(100 * r.ci_low, 2)}; {tr(100 * r.ci_high, 2)}]"
                                   for r in rr)
            add(f"| {lab} | {'km başına' if mod == 'dist_km' else 'otoyol hücresi'} | {cells_txt} |")
    add("\n- Otoyol kontrolü eğimi neredeyse hiç değiştirmiyor: uzaklık etkisi 'uzak hücreler otoyol' olduğu için değil.")
    add("- 2+ km bandında maç sonrası etki hâlâ sıfırdan farklı: dağılan kalabalık stadyumdan birkaç km uzağa kadar hissediliyor.\n")
    add("![Hücre haritası](figures/ext_cell_map.png)\n")

    # --- seyirci
    if e4 is not None and len(e4):
        add("## 3. Seyirci sayısı: doz-etki (E4)\n")
        add("Kaynak: İngilizce Wikipedia kulüp sezon sayfaları (`src/collect_attendance.py`, ham tablo "
            "`data/external/attendance_wikipedia_2021_2025.csv`). Her eşleşmede Wikipedia skoru TFF skoruyla "
            "karşılaştırıldı; uyuşmayan yok. Seyirci sayısı bilinen seyircili maçlar:\n")
        add("| Stadyum | Maç | En az | Medyan | En çok |")
        add("|---|---|---|---|---|")
        for r in info["e4"]["by_stadium"]:
            add(f"| {ST_NAME[r['stadium_id']]} | {r['size']} | {r['min']:,} | {r['median']:,} | {r['max']:,} |".replace(",", "."))
        add("\nBeşiktaş ve Kasımpaşa'da birçok maçın seyircisi Wikipedia'da yok; bu maçlar E4'e girmedi. Eksiklik "
            "seyirciyle ilişkili olabilir (küçük maçlar daha az yazılıyor), bu bir sınırlılık.\n")
        add("| Model | Maç öncesi | Maç sırası | Maç sonrası |")
        add("|---|---|---|---|")
        for mname, lab in [("E4a_within_stadium", "Stadyum içi (asıl test)"), ("E4b_pooled", "Stadyumlar arası dahil")]:
            rr = [e4[(e4.model == mname) & (e4.window == w)].iloc[0] for w in WINDOWS]
            add(f"| {lab} | " + " | ".join(f"{tr(100 * r.coef, 2)} [{tr(100 * r.ci_low, 2)}; {tr(100 * r.ci_high, 2)}], "
                                          f"p {pfmt(r.p_two_sided)}" for r in rr) + " |")
        add("\nSayılar: her 10.000 ek seyirci için etkideki değişim (yüzde puan; negatif = daha fazla yavaşlama).\n")
        add("| Seyirci bandı | Maç | Maç öncesi | Maç sırası | Maç sonrası |")
        add("|---|---|---|---|---|")
        eb = e4_bands.set_index(["window", "att_band"])
        for band in ["<10 bin", "10-30 bin", "30 bin+"]:
            rr = [eb.loc[(w, band)] for w in WINDOWS]
            add(f"| {band} | {int(rr[0].n_matches)} | " + " | ".join(ci(r) for r in rr) + " |")
        add("\n![Seyirci bantları](figures/ext_attendance_bands.png)\n")
        add("![Seyirci ve maç sonrası etki](figures/ext_attendance_scatter.png)\n")
        add("- 'Stadyum içi' model en önemli satır: büyük stadyum = büyük etki farkını dışarıda bırakıp yalnızca aynı "
            "stadyumun kalabalık ve tenha maçlarını karşılaştırıyor. Eğim yine negatif ve anlamlı.")
        add("- Doz-etki ilişkisi nedensellik için güçlü bir işaret (Bradford Hill ölçütlerinden 'biyolojik gradyan'). "
            "Yine de seyirci sayısı rastgele değil: önemli maçlar hem kalabalık hem farklı olabilir.\n")

    # --- sonuç
    add("## 4. Maç sonucu ve derbi (E1)\n")
    add(f"Maç sayıları (ana örneklem, {counts['n_matches']} maç): ev sahibi kazandı {counts['home_win']}, berabere "
        f"{counts['draw']}, kaybetti {counts['home_loss']}; derbi {counts['derby']}; seyircili {counts['fans_matches']}.\n")
    add("**Ham (her sonuç grubu için ayrı M1, yalnız seyircili maçlar):**\n")
    add("| Grup | Maç | Maç öncesi | Maç sırası | Maç sonrası |")
    add("|---|---|---|---|---|")
    for gk, glab in GROUP.items():
        rr = [groups[(groups.group == gk) & (groups.window == w)].iloc[0] for w in WINDOWS]
        add(f"| {glab} | {int(rr[0].n_matches)} | " + " | ".join(ci(r) for r in rr) + " |")
    add("\n**Düzeltilmiş (etkileşim modeli; referans: berabere, derbi değil, hafta içi, FB):** yüzde puan farkı, "
        "BH-FDR q değeri (sonuç ve derbi terimleri üzerinde).\n")
    add("| Model | Terim | Maç öncesi | Maç sırası | Maç sonrası |")
    add("|---|---|---|---|---|")
    labs = {"home_win": "Kazandı", "home_loss": "Kaybetti", "is_derby": "Derbi"}
    for mname, mlab in [("E1_all", "Tüm maçlar"), ("E1_fans_only", "Seyircili maçlar")]:
        for mod, ml in labs.items():
            rr = [e1[(e1.model == mname) & (e1.window == w) & (e1.moderator == mod)].iloc[0] for w in WINDOWS]
            add(f"| {mlab} | {ml} | " + " | ".join(f"{tr(100 * r.coef)} (q={tr(r.q_bh_fdr, 3)})" for r in rr) + " |")
    add("\n![Sonuç ve derbi](figures/ext_result_derby.png)\n")
    add("- **Doğal yanlışlama testi:** Sonuç maç bitmeden bilinmez; bu yüzden 'maç öncesi' sütununda sonuç etkisi "
        "sıfır olmalı. Öyle çıktı. Model gelecekten bilgi sızdırmıyor.")
    add("- Ham tabloda kazanılan maçlarda düşüş daha büyük görünüyor; ama düzeltilmiş modelde fark kayboluyor. Sebep: "
        "FB ve GS evde daha çok kazanıyor ve zaten en büyük etkiler bu stadyumlarda. Sunumda 'korelasyon ≠ nedensellik' "
        "örneği olarak kullanılabilir.\n")

    # --- permütasyon
    add("## 5. Permütasyon testi (E3)\n")
    add(f"Her maçın günleri (maç günü + kontrol günleri, medyan {tr(e3.median_days_per_match.iloc[0], 0)} gün) "
        f"arasında 'maç günü' etiketi rastgele verildi ve M1 yeniden tahmin edildi ({int(e3.n_perm.iloc[0])} kez).\n")
    add("| Pencere | Gerçek etki (%) | Permütasyon %95 aralığı (%) | p (tek yönlü) | Holm p |")
    add("|---|---|---|---|---|")
    for r in e3.itertuples(index=False):
        add(f"| {WLAB[r.window]} | {tr(r.effect_pct_obs, 2)} | [{tr(r.perm_p2_5_pct, 2)}; {tr(r.perm_p97_5_pct, 2)}] | "
            f"{tr(r.p_one_sided, 4)} | {tr(r.p_holm, 4)} |")
    add("\n![Permütasyon](figures/ext_permutation.png)\n")
    add("- p değeri 1/(permütasyon+1)'den küçük olamaz; tablodaki değer 'hiçbir permütasyon gerçek kadar uç değil' demek.")
    add("- Bu test, kontrol günlerinin birden çok maçta tekrar kullanılması ve kümelenmiş SE'nin küçük örneklem "
        "varsayımları gibi endişelerden bağımsızdır.\n")

    add("## 6. Sınırlılıklar\n")
    add("- Hepsi keşifsel; H1 tek birincil hipotez. Çoklu test için ilgili tablolarda BH-FDR verildi.")
    add("- Mesafe hücre merkezinden ölçülüyor (hücre ≈ 0,9 × 0,6 km); 1 km altı çözünürlük yok.")
    add("- Seyirci verisi Wikipedia'dan; BJK ve KAS'ta eksik. Skor kontrolü eşleşmenin doğru olduğunu gösteriyor, "
        "sayıların kendisi kaynağa bağlı.")
    add("- Maç sonucu sonradan bilinen bir şey; 'maç sonrası' farkı sonucun kendisinden değil, sonuçla birlikte "
        "değişen başka şeylerden (kutlama, erken çıkış) de gelebilir.\n")
    add("## 7. Yeniden üretim\n")
    add("```powershell\n.\\.venv\\Scripts\\python.exe src/collect_attendance.py\n"
        ".\\.venv\\Scripts\\python.exe src/model_extensions.py\n```\n")
    (REPORTS / "EXTENSIONS_RAPORU.md").write_text("\n".join(L), encoding="utf-8")


def main():
    rd = lambda n: pd.read_csv(PROCESSED / n)  # noqa: E731
    e1, groups = rd("ext_result_heterogeneity.csv"), rd("ext_result_groups.csv")
    e2 = {"slopes": rd("ext_distance_slopes.csv"), "bands": rd("ext_distance_bands.csv"),
          "per_cell": rd("ext_cell_effects.csv")}
    e3, draws, cells = rd("ext_permutation.csv"), rd("ext_permutation_draws.csv"), rd("ext_cells.csv")
    e4 = rd("ext_attendance_slopes.csv") if (PROCESSED / "ext_attendance_slopes.csv").exists() else None
    e4b = rd("ext_attendance_bands.csv") if (PROCESSED / "ext_attendance_bands.csv").exists() else None
    info = json.loads((PROCESSED / "ext_manifest.json").read_text(encoding="utf-8"))
    make_figures(e1, groups, e2, e3, draws, cells, e4, e4b)
    write_report(e1, groups, info["e1_counts"], e2, e3, cells, info, e4, e4b)
    print("Rapor: reports/EXTENSIONS_RAPORU.md")


if __name__ == "__main__":
    main()
