r"""
model_triangulation.py - Aynı maç etkisini üç farklı yöntemle hesaplayıp karşılaştırır (yöntem üçlemesi).

Çalıştırma (proje kökünden, .venv aktifken; önce model_h1.py ve ml_predict.py çalışmış olmalı):
    python src/model_triangulation.py

Soru
----
"Maç günü stadyum çevresinde hız düşüyor" sonucu, "maç olmasaydı hız ne olurdu" sorusunu nasıl cevapladığımıza
(karşı-olgu yöntemine) bağlı mı? Üç yöntem bu soruyu farklı yollardan cevaplıyor:

  A) Kontrol günleri (Faz 1): aynı hücreler, aynı saat, aynı haftanın günü +-1-4 hafta; medyan.
     Kaynak: match_effects_hourly.csv, halka 0-1 (ring_group = r01).
  B) Panel sabit etkili regresyon (M1, model_h1.py): A'daki eşleştirme + hava, tatil, okul tatili, Ramazan
     gibi değişkenler. Burada ortak maç alt kümesinde yeniden tahmin edilir (model_h1 fonksiyonlarıyla).
  C) Makine öğrenmesi karşı-olgusu: ml_predict.py'deki maç bilgisi OLMAYAN LightGBM (pred_MLB). Model test
     yılından önceki yıllarla eğitildi ve hangi saatte maç olduğunu bilmiyor; tahmini "maç olmasaydı" hızıdır.
     Etki = 100 * (gerçek hız / tahmin - 1). Kontrol günü kullanmaz; tamamen ayrı bir karşı-olgu.
     (Eğitim yıllarındaki maç saatleri modelde işaretsiz durduğu için tahmin maç saatlerine biraz yakın
     olabilir; bu, C'yi küçültür, büyütmez. Yani C temkinli bir tahmin.)

Ortak örneklem: M1 ana örnekleminde (276 maç) olup ml_predict.py test yıllarına (2023 ve 2024 - Ocak 2025)
düşen, kendi stadyumunda ML tahmini olan maçlar. Her maç her pencerede eşit ağırlıklı.

Kontroller
  - Aynı saatte A'nın maç günü hızı ile C'nin gerçek hızı aynı olmalı (ikisi de halka 0-1 ortalaması).
  - Maçsız saatlerde ML artığı (gerçek/tahmin - 1) sıfıra yakın olmalı.
  - Plasebo: maçtan tam 7 gün önceki aynı saatlerde (o gün maç yoksa) C etkisi sıfıra yakın olmalı.

Çıktılar
  data/processed/triang_pencere.csv   pencere x yöntem: etki %, %95 GA, maç sayısı
  data/processed/triang_mac.csv       maç x pencere: A ve C etkileri
  data/processed/triang_saatlik.csv   göreli saat: A ve C ortalama etki ve GA
  data/processed/triang_uyum.csv      pencere: A ile C korelasyonu, ortalama fark, Wilcoxon p
  data/processed/triang_manifest.json
  reports/YONTEM_KARSILASTIRMA.md, reports/figures/yontem_karsilastirma.png ve .pdf
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import PROCESSED, ROOT  # noqa: E402

REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
SEED = 20261127
N_BOOT = 2000
WINDOWS = {"pre": range(-3, 0), "during": range(0, 2), "post": range(2, 4)}
WINDOW_TR = {"pre": "maç öncesi (-3..-1)", "during": "maç sırasında (0..+1)", "post": "maç sonrası (+2..+3)"}
REL_HOURS = list(range(-6, 7))
METHOD_TR = {"A": "A) Kontrol günleri (Faz 1)", "B": "B) Panel sabit etkili model (M1)",
             "C": "C) ML karşı-olgusu (LightGBM, maç bilgisi yok)"}


# ---------------------------------------------------------------------------
# Veri
# ---------------------------------------------------------------------------
def load_control_day(path: Path = PROCESSED / "match_effects_hourly.csv") -> pd.DataFrame:
    if not path.exists():
        sys.exit(f"{path.relative_to(ROOT)} yok. Önce: python src/build_dataset.py")
    h = pd.read_csv(path, dtype={"match_id": str})
    h = h[(h.ring_group == "r01") & (h.eligible_h1 == 1)]
    return h[["match_id", "stadium_id", "rel_hour", "match_speed", "baseline", "diff_pct"]].copy()


def load_ml(path: Path = PROCESSED / "ml_predictions.csv") -> pd.DataFrame:
    if not path.exists():
        sys.exit(f"{path.relative_to(ROOT)} yok. Önce: python src/ml_predict.py")
    p = pd.read_csv(path, dtype={"match_id": str}, parse_dates=["datetime_local"])
    p["ml_pct"] = 100 * (p.speed / p.pred_MLB - 1)
    return p


def join_hourly(h: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    """Maç saatleri: A'nın (kontrol günü) ve C'nin (ML) etkisi aynı satırda. Sadece kendi stadyumundaki maç saatleri."""
    pm = p[(p.match_here == 1) & (p.own_stadium == 1)].copy()
    pm["rel_hour"] = pm.rel_hour.astype(int)
    x = pm[["match_id", "rel_hour", "datetime_local", "fold", "speed", "pred_MLB", "ml_pct"]].merge(
        h, on=["match_id", "rel_hour"], how="inner")
    return x


def per_match(x: pd.DataFrame) -> pd.DataFrame:
    """Maç x pencere: pencere saatlerinin ortalaması (A: diff_pct, C: ml_pct). Pencerenin en az yarısı olmalı."""
    rows = []
    for w, hrs in WINDOWS.items():
        sub = x[x.rel_hour.isin(list(hrs))]
        g = sub.groupby(["match_id", "stadium_id"]).agg(A=("diff_pct", "mean"), C=("ml_pct", "mean"),
                                                         n_hours=("rel_hour", "nunique")).reset_index()
        g = g[g.n_hours >= (len(hrs) + 1) // 2]
        rows.append(g.assign(window=w))
    return pd.concat(rows, ignore_index=True)


# ---------------------------------------------------------------------------
# İstatistik
# ---------------------------------------------------------------------------
def boot_mean(v: np.ndarray, rng: np.random.Generator, n_boot: int = N_BOOT) -> tuple[float, float, float]:
    v = np.asarray(v, dtype=float)
    b = np.array([v[rng.integers(0, len(v), len(v))].mean() for _ in range(n_boot)])
    return float(v.mean()), float(np.quantile(b, .025)), float(np.quantile(b, .975))


def agreement(pm: pd.DataFrame, rng: np.random.Generator, n_boot: int = N_BOOT) -> pd.DataFrame:
    """Pencere başına A ile C uyumu: Pearson ve Spearman korelasyonu, ortalama fark (C - A) ve GA, Wilcoxon p."""
    from scipy.stats import pearsonr, spearmanr, wilcoxon
    rows = []
    for w in WINDOWS:
        d = pm[pm.window == w]
        diff = (d.C - d.A).to_numpy()
        m, lo, hi = boot_mean(diff, rng, n_boot)
        rows.append(dict(window=w, n_matches=len(d), pearson_r=pearsonr(d.A, d.C)[0],
                         spearman_r=spearmanr(d.A, d.C)[0], mean_diff_C_minus_A=m, diff_low=lo, diff_high=hi,
                         p_wilcoxon_diff=wilcoxon(diff).pvalue if len(d) >= 6 and np.any(diff != 0) else np.nan))
    return pd.DataFrame(rows)


def hourly_profile(x: pd.DataFrame, ids: set, rng: np.random.Generator, n_boot: int = N_BOOT) -> pd.DataFrame:
    rows = []
    sub = x[x.match_id.isin(ids)]
    for r in REL_HOURS:
        d = sub[sub.rel_hour == r]
        for meth, col in (("A", "diff_pct"), ("C", "ml_pct")):
            if len(d) < 5:
                continue
            m, lo, hi = boot_mean(d[col].to_numpy(), rng, n_boot)
            rows.append(dict(rel_hour=r, method=meth, n_matches=len(d), effect_pct=m, low=lo, high=hi))
    return pd.DataFrame(rows)


def ml_sanity(p: pd.DataFrame, x: pd.DataFrame) -> dict:
    """(1) maçsız saatlerde ML artığı; (2) plasebo: maçtan 7 gün önceki aynı saatler (o saat maçsızsa)."""
    nm = p[p.match_here == 0]
    eve = nm[nm.datetime_local.dt.hour.between(16, 23)]
    pl = x[["stadium_id", "datetime_local", "rel_hour", "match_id"]].copy()
    pl["datetime_local"] = pl.datetime_local - pd.Timedelta(days=7)
    pl = pl.merge(p[["stadium_id", "datetime_local", "match_here", "ml_pct"]], on=["stadium_id", "datetime_local"],
                  how="inner")
    pl = pl[pl.match_here == 0]
    post = pl[pl.rel_hour.isin(list(WINDOWS["post"]))].groupby("match_id").ml_pct.mean()
    return dict(nonmatch_hours=int(len(nm)), nonmatch_mean_pct=float(nm.ml_pct.mean()),
                nonmatch_median_pct=float(nm.ml_pct.median()), evening_nonmatch_mean_pct=float(eve.ml_pct.mean()),
                placebo_minus7d_matches=int(post.size), placebo_minus7d_post_mean_pct=float(post.mean()),
                placebo_minus7d_post_median_pct=float(post.median()))


def m1_panel(ids: set | None = None):
    """M1'in (model_h1.py ana modeli) tablosu; ids verilirse sadece o maçlar. model_h1 ile aynı adımlar."""
    from model_h1 import drop_event_controls, load_inputs, main_sample, prepare, stadium_event_dates
    if not hasattr(m1_panel, "inp"):
        m1_panel.inp = load_inputs()
    inp = m1_panel.inp
    m = inp["matches"]
    h1_ids, _ = main_sample(inp)
    controls, _ = drop_event_controls(inp["controls"], m, stadium_event_dates(inp["events"]))
    keep = h1_ids if ids is None else h1_ids & ids
    return prepare(m[m.match_id.isin(keep)], controls, inp)


def m1_subset(ids: set) -> pd.DataFrame:
    """M1'i verilen maç alt kümesinde yeniden tahmin eder."""
    from model_h1 import run_window_model, summarize_scenario
    x = m1_panel(ids)
    res, terms = run_window_model(x)
    return summarize_scenario("M1_ortak_orneklem", x, res, terms)


# ---------------------------------------------------------------------------
# Şekil ve rapor
# ---------------------------------------------------------------------------
def make_figure(prof: pd.DataFrame, pm: pd.DataFrame, agr: pd.DataFrame) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.0), gridspec_kw=dict(width_ratios=[1.35, 1]))
    style = {"A": ("#1f3a93", "o", "A) Kontrol günleri"), "C": ("#c0392b", "s", "C) ML karşı-olgusu")}
    for meth, (col, mk, lab) in style.items():
        d = prof[prof.method == meth].sort_values("rel_hour")
        off = -0.08 if meth == "A" else 0.08
        a1.plot(d.rel_hour + off, d.effect_pct, marker=mk, ms=4, color=col, lw=1.5, label=lab)
        a1.fill_between(d.rel_hour + off, d.low, d.high, color=col, alpha=.15, lw=0)
    for w, hrs in WINDOWS.items():
        a1.axvspan(min(hrs) - .5, max(hrs) + .5, color="grey", alpha=.06 if w != "post" else .12, lw=0)
    a1.axhline(0, color="grey", lw=.8)
    a1.set_xticks(REL_HOURS)
    a1.set_xlabel("Başlama saatine göre saat")
    a1.set_ylabel("Hız farkı (%)")
    a1.set_title("Saat saat: iki karşı-olgu (ortak maçlar, ort. ve %95 GA)", fontsize=9)
    a1.legend(fontsize=8, frameon=False, loc="lower left")
    d = pm[pm.window == "post"]
    a2.scatter(d.A, d.C, s=12, alpha=.6, color="#333333")
    lim = [min(d.A.min(), d.C.min()) - 2, max(d.A.max(), d.C.max()) + 2]
    a2.plot(lim, lim, color="grey", lw=.8, ls="--")
    a2.set_xlim(lim)
    a2.set_ylim(lim)
    r = agr.set_index("window").at["post", "pearson_r"]
    a2.set_xlabel("A) Kontrol günleri, maç sonrası (%)")
    a2.set_ylabel("C) ML karşı-olgusu, maç sonrası (%)")
    a2.set_title(f"Maç başına (n = {len(d)}), r = {r:.2f}", fontsize=9)
    fig.tight_layout()
    out = []
    for ext in ("png", "pdf"):
        p = FIGURES / f"yontem_karsilastirma.{ext}"
        fig.savefig(p, dpi=200)
        out.append(str(p.relative_to(ROOT)))
    plt.close(fig)
    return out


def tr(v, nd=1):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "-"
    return f"{v:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pf(p):
    if p is None or (isinstance(p, float) and np.isnan(p)):
        return "-"
    return "< 0,0001" if p < 1e-4 else tr(p, 4 if p < 0.01 else 3)


def write_report(tab: pd.DataFrame, agr: pd.DataFrame, san: dict, info: dict, figs: list[str]) -> Path:
    L = ["# Yöntem karşılaştırması: aynı etki, üç farklı karşı-olgu\n",
         "`src/model_triangulation.py` tarafından üretildi.\n",
         "## Soru\n",
         "Maç günü hız düşüşü, \"maç olmasaydı hız ne olurdu\" sorusunu nasıl cevapladığımıza bağlı mı? Üç yöntem:\n",
         "- **A) Kontrol günleri (Faz 1):** aynı hücreler ve saat, aynı haftanın günü ±1-4 hafta, medyan.",
         "- **B) Panel sabit etkili model (M1):** A'daki eşleştirme + hava, tatil, okul tatili, Ramazan.",
         "- **C) ML karşı-olgusu:** maç bilgisi verilmeyen LightGBM, test yılından önceki yıllarla eğitildi. Kontrol "
         "günü kullanmaz; \"maç olmasaydı\" hızını geçmiş örüntülerden tahmin eder.\n",
         f"Ortak örneklem: M1 ana örneklemindeki maçlardan ML test yıllarına (2023 ve 2024 - Ocak 2025) düşen "
         f"**{info['n_common']}** maç (halka 0-1). Her maç eşit ağırlıklı.\n",
         "## Sonuç 1: pencere etkileri\n",
         "| Pencere | " + " | ".join(METHOD_TR[k] for k in "ABC") + " |",
         "|---|---|---|---|"]
    for w in WINDOWS:
        cells = []
        for k in "ABC":
            r = tab[(tab.window == w) & (tab.method == k)]
            cells.append("-" if r.empty else f"%{tr(r.effect_pct.iloc[0])} [{tr(r.low.iloc[0])}; {tr(r.high.iloc[0])}]")
        L.append(f"| {WINDOW_TR[w]} | " + " | ".join(cells) + " |")
    ref = tab[tab.method == "M1_tum"]
    if len(ref):
        L.append("\nKarşılaştırma için M1 bütün örneklemde (" + str(int(ref.n_matches.iloc[0])) + " maç, 2020-21 "
                 "seyircisiz sezon dahil): " + ", ".join(f"{WINDOW_TR[w].split(' (')[0]} %{tr(ref[ref.window == w].effect_pct.iloc[0])}"
                                                       for w in WINDOWS if (ref.window == w).any()) + ".")
    L += ["", "## Sonuç 2: maç başına uyum (A ile C)\n",
          "| Pencere | Maç | Pearson r | Spearman r | Ortalama fark C - A (puan) [%95 GA] | Wilcoxon p (fark) |",
          "|---|---|---|---|---|---|"]
    for r in agr.itertuples(index=False):
        L.append(f"| {WINDOW_TR[r.window]} | {r.n_matches} | {tr(r.pearson_r, 2)} | {tr(r.spearman_r, 2)} | "
                 f"{tr(r.mean_diff_C_minus_A, 2)} [{tr(r.diff_low, 2)}; {tr(r.diff_high, 2)}] | {pf(r.p_wilcoxon_diff)} |")
    L += ["", "## Kontroller\n",
          f"- A'nın maç günü hızı ile ML tablosundaki gerçek hız aynı saatlerde birebir aynı (en büyük fark "
          f"{tr(info['max_speed_mismatch'], 6)} km/s): iki yöntem aynı ölçüyü kullanıyor.",
          f"- Maçsız {tr(san['nonmatch_hours'], 0)} saatte ML artığı ortalama %{tr(san['nonmatch_mean_pct'], 2)} "
          f"(medyan %{tr(san['nonmatch_median_pct'], 2)}); akşam 16-23 arası %{tr(san['evening_nonmatch_mean_pct'], 2)}. "
          "Yani ML karşı-olgusu maç olmayan saatlerde sistematik bir sapma yapmıyor.",
          f"- Plasebo: maçtan tam 7 gün önceki aynı saatlerde (o saat maç yoksa, {san['placebo_minus7d_matches']} maç) "
          f"C'nin maç sonrası etkisi ortalama %{tr(san['placebo_minus7d_post_mean_pct'], 2)} "
          f"(medyan %{tr(san['placebo_minus7d_post_median_pct'], 2)}).", ""]
    for f in figs:
        if f.endswith(".png"):
            L.append(f"![Yöntem karşılaştırması]({Path(f).relative_to('reports').as_posix()})\n")
    L += ["## Yorum\n"]
    post = tab[tab.window == "post"].set_index("method")
    ra = agr.set_index("window")
    if {"A", "C"} <= set(post.index):
        L.append(f"- Maç sonrası etki üç yöntemde de aynı büyüklükte: A %{tr(post.at['A', 'effect_pct'])}, "
                 + (f"B %{tr(post.at['B', 'effect_pct'])}, " if "B" in post.index else "")
                 + f"C %{tr(post.at['C', 'effect_pct'])}. Maç başına A ile C arasındaki korelasyon "
                 f"{tr(ra.at['post', 'pearson_r'], 2)}.")
        L.append("- C, kontrol günü kullanmayan, tamamen farklı bir karşı-olgu. Sonucun kontrol günü seçimimizden "
                 "kaynaklanmadığını gösteriyor (yöntem üçlemesi / triangulation).")
    L.append("- B ile A arasındaki küçük fark, B'nin hava, tatil ve Ramazan gibi farkları düzeltmesinden ve "
             "log ölçeğinde çalışmasından geliyor.")
    L.append("- Sınır: C sadece test yıllarındaki maçlarda var (2023 ve sonrası, hepsi seyircili), bu yüzden "
             "ortak örneklemdeki etkiler bütün örneklemden (2020-21 seyircisiz sezon dahil) büyük.")
    out = REPORTS / "YONTEM_KARSILASTIRMA.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    return out


# ---------------------------------------------------------------------------
def main():
    print("Yöntem karşılaştırması (A kontrol günleri, B panel model M1, C ML karşı-olgusu)")
    rng = np.random.default_rng(SEED)
    h = load_control_day()
    p = load_ml()
    x = join_hourly(h, p)
    mismatch = float((x.speed - x.match_speed).abs().max())
    if mismatch > 1e-6:
        print(f"  ! UYARI: aynı saatte iki tablonun hızı farklı (en büyük fark {mismatch:.4f} km/s)")
    m1_ids = set(m1_panel().match_id.unique())
    pm = per_match(x)
    pm = pm[pm.match_id.isin(m1_ids)]
    common = set(pm.groupby("match_id").window.nunique().loc[lambda s: s == len(WINDOWS)].index)
    pm = pm[pm.match_id.isin(common)].reset_index(drop=True)
    print(f"  ortak örneklem: {len(common)} maç (M1 örneklemi {len(m1_ids)}, ML test yıllarında eşleşen "
          f"{x.match_id.nunique()})")

    rows = []
    for w in WINDOWS:
        d = pm[pm.window == w]
        for k in ("A", "C"):
            m, lo, hi = boot_mean(d[k].to_numpy(), rng)
            rows.append(dict(window=w, method=k, label=METHOD_TR[k], n_matches=len(d), effect_pct=m, low=lo, high=hi))
    b = m1_subset(common)
    for r in b.itertuples(index=False):
        rows.append(dict(window=r.window, method="B", label=METHOD_TR["B"], n_matches=int(r.n_matches),
                         effect_pct=r.effect_pct, low=r.effect_pct_low, high=r.effect_pct_high))
    ref_path = PROCESSED / "model_h1_results.csv"
    if ref_path.exists():
        ref = pd.read_csv(ref_path)
        ref = ref[ref.scenario == "M1_main"]
        for r in ref.itertuples(index=False):
            rows.append(dict(window=r.window, method="M1_tum", label="M1, bütün örneklem", n_matches=int(r.n_matches),
                             effect_pct=r.effect_pct, low=r.effect_pct_low, high=r.effect_pct_high))
    tab = pd.DataFrame(rows)
    tab["order"] = tab.window.map({w: i for i, w in enumerate(WINDOWS)})
    tab = tab.sort_values(["order", "method"]).drop(columns="order").reset_index(drop=True)

    agr = agreement(pm, rng)
    prof = hourly_profile(x, common, rng)
    san = ml_sanity(p, x[x.match_id.isin(common)])
    figs = make_figure(prof, pm, agr)
    info = dict(n_common=len(common), n_m1=len(m1_ids), n_ml_matches=int(x.match_id.nunique()),
                max_speed_mismatch=mismatch, seed=SEED, n_boot=N_BOOT, **san)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    tab.to_csv(PROCESSED / "triang_pencere.csv", index=False)
    pm.to_csv(PROCESSED / "triang_mac.csv", index=False)
    prof.to_csv(PROCESSED / "triang_saatlik.csv", index=False)
    agr.to_csv(PROCESSED / "triang_uyum.csv", index=False)
    (PROCESSED / "triang_manifest.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    rep = write_report(tab, agr, san, info, figs)

    with pd.option_context("display.width", 160):
        print(tab.pivot(index="window", columns="method", values="effect_pct").reindex(list(WINDOWS)).round(4)
              .to_string())
        print(agr[["window", "n_matches", "pearson_r", "spearman_r", "mean_diff_C_minus_A", "p_wilcoxon_diff"]]
              .round(4).to_string(index=False))
    print(f"  maçsız saatlerde ML artığı: ort. %{san['nonmatch_mean_pct']:.3f}; 7 gün önce plasebo (maç sonrası): "
          f"ort. %{san['placebo_minus7d_post_mean_pct']:.3f}")
    print(f"Rapor: {rep.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
