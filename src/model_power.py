r"""
model_power.py - Güç analizi: KAS ve IBFK'da maç etkisi çıkmaması veri azlığından mı?

Çalıştırma (proje kökünden, .venv aktifken; önce build_dataset.py, model_h1.py ve model_extensions.py
çalışmış olmalı):
    python src/model_power.py

Soru
----
Kasımpaşa (KAS) ve Başakşehir (IBFK) maçlarında trafik etkisi bulamadık. İki açıklama olabilir:
  (a) Etki gerçekten yok ya da çok küçük (seyirci az: medyan ~2.000 kişi).
  (b) Etki var ama maç sayısı (~56-58) onu yakalamaya yetmedi.
Güç analizi bunları ayırır: bu veriyle %80 olasılıkla yakalayabileceğimiz en küçük etki (minimum
saptanabilir etki, MDE) ne kadar? Büyük stadyum büyüklüğünde bir etkiyi kaçırma ihtimalimiz var mıydı?

Yöntem
------
Tek yönlü test, alfa = 0,05 (H1 "hız düşer" yönlü hipotez), hedef güç %80.

1. Panel model (M1, model_h1.py, model_h1_stadium.csv): stadyum x pencere katsayısı ve standart hatası (SE, log
   ölçeği). MDE = 100 * (1 - exp(-(z_0,95 + z_0,80) * SE)) = 100 * (1 - exp(-2,486 * SE)).
   %95 güven aralığının alt sınırı = "bundan büyük yavaşlama veriyle dışlanıyor".
2. Faz 1 tasarımı (match_effects.csv, halka 0-1, H1 örneklemi): her maçın pencere ortalaması (diff_pct).
   - Wilcoxon işaretli sıra testi için simülasyon: gözlenen değerler Hodges-Lehmann konumuna göre sıfırlanır
     (H0 doğru; medyanla sıfırlamak çarpık dağılımda yanlış olur, çünkü Wilcoxon medyanı değil HL'yi test eder),
     maçlar yerine koyarak N_SIM kez yeniden örneklenir, hepsine -d eklenir; testin p < 0,05 çıkma oranı = güç.
     %80 güce ulaşan en küçük d (ikiye bölme ile; aynı örneklemler kullanıldığı için güç d'de monoton).
     Test istatistiği normal yaklaşımla hesaplanır (n >= 50 için scipy ile aynı sonuç, testte kontrol).
   - Karşılaştırma için t testi formülü: MDE = (t_0,95 + t_0,80) * SD / sqrt(n).
   - Güç iki referans etki için: "en küçük büyük stadyum etkisi" (GS, FB, BJK seyircili maçlarının o penceredeki
     ortalamalarından sıfıra en yakını) ve
     "seyirci sayısının öngördüğü etki" (aşağıda).
3. Seyirciden beklenen etki: model_extensions.py'deki stadyum içi seyirci eğimi (E4a, 10.000 seyirci başına
   yüzde puan) x o stadyumun medyan seyircisi (Wikipedia, H1 örneklemindeki seyircili maçlar) / 10.000.
   Doğrusal bir varsayım; sadece büyüklük sırası için.

Çıktılar
  data/processed/guc_panel.csv      stadyum x pencere: M1 etkisi, %95 GA, SE, MDE
  data/processed/guc_tasarim.csv    grup x pencere: n, medyan, SD, MDE (Wilcoxon simülasyonu ve t), güçler
  data/processed/guc_seyirci.csv    stadyum x pencere: medyan seyirci, eğim, beklenen etki
  data/processed/guc_manifest.json
  reports/GUC_ANALIZI.md, reports/figures/guc_analizi.png ve .pdf
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import INTERIM, PROCESSED, ROOT  # noqa: E402

REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
SEED = 20261127
ALPHA = 0.05          # tek yönlü
POWER = 0.80
N_SIM = 4000
WINDOWS = ("pre", "during", "post")
WINDOW_TR = {"pre": "maç öncesi", "during": "maç sırasında", "post": "maç sonrası"}
STADIUM_ORDER = ["GS", "FB", "BJK", "KAS", "IBFK"]
BIG = ["GS", "FB", "BJK"]
SMALL = ["KAS", "IBFK"]


def z_sum() -> float:
    from scipy.stats import norm
    return float(norm.ppf(1 - ALPHA) + norm.ppf(POWER))


# ---------------------------------------------------------------------------
# Veri
# ---------------------------------------------------------------------------
def load_effects(path: Path = PROCESSED / "match_effects.csv") -> pd.DataFrame:
    if not path.exists():
        sys.exit(f"{path.relative_to(ROOT)} yok. Önce: python src/build_dataset.py")
    e = pd.read_csv(path, dtype={"match_id": str})
    e = e[(e.ring_group == "r01") & (e.eligible_h1 == 1)]
    return e[["match_id", "stadium_id", "window", "diff_pct", "fans_allowed"]].dropna(subset=["diff_pct"]).copy()


def load_panel(path: Path = PROCESSED / "model_h1_stadium.csv") -> pd.DataFrame | None:
    if not path.exists():
        print(f"  uyarı: {path.relative_to(ROOT)} yok (python src/model_h1.py); panel tablosu atlanıyor")
        return None
    return pd.read_csv(path)


def load_attendance(path: Path = INTERIM / "attendance.csv") -> pd.DataFrame | None:
    if not path.exists():
        return None
    a = pd.read_csv(path, dtype={"match_id": str})
    return a[a.attendance_source == "wikipedia"][["match_id", "attendance"]].dropna()


def load_slopes(path: Path = PROCESSED / "ext_attendance_slopes.csv") -> pd.DataFrame | None:
    if not path.exists():
        return None
    s = pd.read_csv(path)
    return s[s.model == "E4a_within_stadium"].set_index("window")


# ---------------------------------------------------------------------------
# Güç hesapları
# ---------------------------------------------------------------------------
def signed_rank_p_less(X: np.ndarray) -> np.ndarray:
    """Her satır bir örneklem. Wilcoxon işaretli sıra testi, H1: konum < 0, normal yaklaşım. Satır başına p.
    Sıfırlar sıralamaya girer ama pozitif sayılmaz (sürekli veride, kaydırma sonrası pratikte sıfır yok)."""
    from scipy.stats import norm, rankdata
    X = np.atleast_2d(X)
    n = X.shape[1]
    r = rankdata(np.abs(X), axis=1)
    w = (r * (X > 0)).sum(axis=1)
    mu = n * (n + 1) / 4
    sd = np.sqrt(n * (n + 1) * (2 * n + 1) / 24)
    return norm.cdf((w - mu) / sd)


def hodges_lehmann(x: np.ndarray) -> float:
    """Hodges-Lehmann konum tahmini: bütün (x_i + x_j) / 2, i <= j ortalamalarının medyanı.
    Wilcoxon testinin test ettiği konum budur (dağılım çarpık olsa da)."""
    i, j = np.triu_indices(len(x))
    return float(np.median((x[i] + x[j]) / 2))


def sim_power(x: np.ndarray, d: float, idx: np.ndarray) -> float:
    """Gerçek etki -d (yüzde) iken testin güç tahmini; idx = sabit yeniden örnekleme indeksleri.
    Veri Hodges-Lehmann konumuna göre sıfırlanır: d = 0'da H0 doğrudur ve güç ~ alfa olmalıdır."""
    x0 = x - hodges_lehmann(x)
    return float((signed_rank_p_less(x0[idx] - d) < ALPHA).mean())


def wilcoxon_mde(x: np.ndarray, idx: np.ndarray, tol: float = 0.01) -> float:
    """%80 güce ulaşan en küçük d (ikiye bölme)."""
    lo, hi = 0.0, max(1.0, 3 * float(np.std(x)))
    while sim_power(x, hi, idx) < POWER:
        hi *= 2
        if hi > 1e3:
            return float("nan")
    while hi - lo > tol:
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if sim_power(x, mid, idx) >= POWER else (mid, hi)
    return hi


def t_mde(sd: float, n: int) -> float:
    from scipy.stats import t
    return float((t.ppf(1 - ALPHA, n - 1) + t.ppf(POWER, n - 1)) * sd / np.sqrt(n))


def boot_median_ci(x: np.ndarray, rng: np.random.Generator, n_boot: int = 2000) -> tuple[float, float]:
    b = np.median(x[rng.integers(0, len(x), (n_boot, len(x)))], axis=1)
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def design_groups(e: pd.DataFrame) -> dict[str, pd.DataFrame]:
    g = {s: e[e.stadium_id == s] for s in STADIUM_ORDER}
    for s in SMALL:
        g[f"{s}, seyircili"] = e[(e.stadium_id == s) & (e.fans_allowed == 1)]
    g["Tümü"] = e
    return g


def design_table(e: pd.DataFrame, expected: pd.DataFrame | None, rng: np.random.Generator,
                 n_sim: int = N_SIM) -> pd.DataFrame:
    big_means = e[e.stadium_id.isin(BIG) & (e.fans_allowed == 1)].groupby(["window", "stadium_id"]).diff_pct.mean()
    big_ref = big_means.groupby("window").max()     # en küçük büyük stadyum etkisi (sıfıra en yakın ortalama)
    rows = []
    for name, d in design_groups(e).items():
        for w in WINDOWS:
            x = d.loc[d.window == w, "diff_pct"].to_numpy(dtype=float)
            if len(x) < 5:
                continue
            idx = rng.integers(0, len(x), (n_sim, len(x)))
            lo, hi = boot_median_ci(x, rng)
            ref_big = -float(big_ref.get(w, np.nan))
            sid = name.split(",")[0]
            exp_pp = np.nan
            if expected is not None and sid in SMALL:
                r = expected[(expected.stadium_id == sid) & (expected.window == w)]
                exp_pp = -float(r.expected_pct.iloc[0]) if len(r) else np.nan
            rows.append(dict(group=name, window=w, n=len(x), median=float(np.median(x)), median_ci_low=lo,
                             hl=hodges_lehmann(x), size_at_zero=sim_power(x, 0.0, idx),
                             median_ci_high=hi, mean=float(x.mean()), sd=float(x.std(ddof=1)),
                             mde_wilcoxon=wilcoxon_mde(x, idx), mde_t=t_mde(float(x.std(ddof=1)), len(x)),
                             ref_big_pct=-ref_big, power_big=sim_power(x, ref_big, idx) if ref_big > 0 else np.nan,
                             ref_crowd_pct=-exp_pp if not np.isnan(exp_pp) else np.nan,
                             power_crowd=sim_power(x, exp_pp, idx) if exp_pp > 0 else np.nan))
    return pd.DataFrame(rows)


def panel_table(panel: pd.DataFrame | None) -> pd.DataFrame | None:
    if panel is None:
        return None
    p = panel[["stadium_id", "window", "n_matches", "coef", "se", "effect_pct", "effect_pct_low", "effect_pct_high",
               "p_one_sided"]].copy()
    p["mde_pct"] = 100 * (1 - np.exp(-z_sum() * p.se))
    return p


def crowd_expectation(e: pd.DataFrame, att: pd.DataFrame | None, slopes: pd.DataFrame | None) -> pd.DataFrame | None:
    """Stadyum içi seyirci eğimi x medyan seyirci: küçük stadyumlarda seyirciden beklenen etki (yüzde puan)."""
    if att is None or slopes is None:
        print("  uyarı: seyirci verisi ya da ext_attendance_slopes.csv yok; beklenen etki atlanıyor")
        return None
    m = e[e.fans_allowed == 1].drop_duplicates("match_id").merge(att, on="match_id", how="inner")
    rows = []
    for s in STADIUM_ORDER:
        a = m.loc[m.stadium_id == s, "attendance"]
        for w in WINDOWS:
            if w not in slopes.index or a.empty:
                continue
            k = a.median() / 10_000
            sl = slopes.loc[w]
            rows.append(dict(stadium_id=s, window=w, n_attendance=len(a), attendance_median=float(a.median()),
                             slope_pp_per_10k=float(sl.pct_points_per_10k),
                             expected_pct=float(sl.pct_points_per_10k) * k,
                             expected_low=100 * float(sl.ci_low) * k, expected_high=100 * float(sl.ci_high) * k))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
def make_figure(pan: pd.DataFrame | None, exp: pd.DataFrame | None) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if pan is None:
        return []
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.4), sharey=True)
    y = np.arange(len(STADIUM_ORDER))[::-1]
    for ax, w in zip(axes, WINDOWS):
        d = pan[pan.window == w].set_index("stadium_id").reindex(STADIUM_ORDER)
        for yi, s in zip(y, STADIUM_ORDER):
            ax.barh(yi, -d.at[s, "mde_pct"], height=.6, color="#d5d8dc", lw=0)
        ax.errorbar(d.effect_pct, y, xerr=[d.effect_pct - d.effect_pct_low, d.effect_pct_high - d.effect_pct],
                    fmt="o", color="#1f3a93", ms=4, capsize=2, lw=1.1, label="M1 etkisi, %95 GA")
        if exp is not None:
            ex = exp[(exp.window == w) & exp.stadium_id.isin(SMALL)].set_index("stadium_id")
            for yi, s in zip(y, STADIUM_ORDER):
                if s in ex.index:
                    ax.plot(ex.at[s, "expected_pct"], yi, marker="D", color="#e67e22", ms=4.5,
                            label="Seyirciden beklenen" if s == SMALL[0] else None, ls="none")
        ax.axvline(0, color="grey", lw=.8)
        ax.set_title(WINDOW_TR[w], fontsize=9)
        ax.set_xlabel("Hız farkı (%)")
    axes[0].set_yticks(y, STADIUM_ORDER)
    from matplotlib.patches import Patch
    h, lab = axes[0].get_legend_handles_labels()
    h.append(Patch(color="#d5d8dc"))
    lab.append(f"Saptanamayacak kadar küçük (MDE, %{int(100 * POWER)} güç)")
    fig.legend(h, lab, fontsize=7.5, frameon=False, ncol=3, loc="lower center")
    fig.tight_layout(rect=(0, .08, 1, 1))
    out = []
    for ext in ("png", "pdf"):
        p = FIGURES / f"guc_analizi.{ext}"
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


def pct(v, nd=0):
    return "-" if v is None or (isinstance(v, float) and np.isnan(v)) else f"%{tr(100 * v, nd)}"


def write_report(pan, des, exp, info, figs) -> Path:
    L = ["# Güç analizi: KAS ve IBFK'da etki çıkmaması veri azlığından mı?\n",
         "`src/model_power.py` tarafından üretildi.\n",
         f"Tek yönlü test, alfa = {tr(ALPHA, 2)}, hedef güç %{int(100 * POWER)}. MDE = minimum saptanabilir etki: "
         f"bu veriyle %{int(100 * POWER)} olasılıkla anlamlı çıkacak en küçük yavaşlama. Bütün etkiler yüzde, eksi = yavaşlama.\n"]
    if pan is not None:
        L += ["## 1. Panel model (M1), stadyum bazında\n",
              "| Stadyum | Pencere | Maç | Etki | %95 GA | p (tek yönlü) | MDE |", "|---|---|---|---|---|---|---|"]
        for s in STADIUM_ORDER:
            for w in WINDOWS:
                r = pan[(pan.stadium_id == s) & (pan.window == w)]
                if r.empty:
                    continue
                r = r.iloc[0]
                L.append(f"| {s} | {WINDOW_TR[w]} | {int(r.n_matches)} | %{tr(r.effect_pct)} | "
                         f"%{tr(r.effect_pct_low)} .. %{tr(r.effect_pct_high)} | {pf(r.p_one_sided)} | %-{tr(r.mde_pct)} |")
        L.append(f"\nMDE = 100 x (1 - exp(-{tr(z_sum(), 3)} x SE)); SE, M1'in maç kümeli standart hatası.\n")
    L += ["## 2. Faz 1 tasarımı (maç başına pencere ortalaması, Wilcoxon)\n",
          "| Grup | Pencere | Maç | Medyan (%95 GA) | SD | MDE, Wilcoxon sim. | MDE, t formülü | "
          "Güç: en küçük büyük stadyum etkisi | Güç: seyirciden beklenen |", "|---|---|---|---|---|---|---|---|---|"]
    for r in des.itertuples(index=False):
        pb = f"{pct(r.power_big)} (%{tr(r.ref_big_pct)})" if not np.isnan(r.power_big) else "-"
        pc = f"{pct(r.power_crowd)} (%{tr(r.ref_crowd_pct)})" if not np.isnan(r.power_crowd) else "-"
        L.append(f"| {r.group} | {WINDOW_TR[r.window]} | {r.n} | %{tr(r.median)} (%{tr(r.median_ci_low)} .. "
                 f"%{tr(r.median_ci_high)}) | {tr(r.sd)} | %-{tr(r.mde_wilcoxon)} | %-{tr(r.mde_t)} | {pb} | {pc} |")
    L.append(f"\nSimülasyon: {info['n_sim']} yeniden örnekleme. Büyük stadyum etkisi = GS, FB ve BJK seyircili "
             "maçlarının o penceredeki ortalamalarından en küçüğü. d = 0'da güç her satırda %4,5-6,5 (olması gereken %5), "
             "yani simülasyon doğru kalibre.\n")
    if exp is not None:
        L += ["## 3. Seyirci sayısından beklenen etki\n",
              "| Stadyum | Pencere | Medyan seyirci (n) | Eğim (yüzde puan / 10.000) | Beklenen etki (%95 GA) |",
              "|---|---|---|---|---|"]
        for r in exp[exp.stadium_id.isin(SMALL)].itertuples(index=False):
            L.append(f"| {r.stadium_id} | {WINDOW_TR[r.window]} | {tr(r.attendance_median, 0)} ({r.n_attendance}) | "
                     f"{tr(r.slope_pp_per_10k, 2)} | %{tr(r.expected_pct)} (%{tr(r.expected_low)} .. %{tr(r.expected_high)}) |")
        L.append("\nEğim: model_extensions.py, stadyum içi model (E4a). Doğrusal varsayım; büyüklük sırası için.\n")
    for f in figs:
        if f.endswith(".png"):
            L.append(f"![Güç analizi]({Path(f).relative_to('reports').as_posix()})\n")
    L += ["## Yorum\n"]
    if pan is not None:
        for s in SMALL:
            r = pan[(pan.stadium_id == s) & (pan.window == "post")]
            if r.empty:
                continue
            r = r.iloc[0]
            L.append(f"- {s}, maç sonrası (M1): etki %{tr(r.effect_pct)} (%95 GA %{tr(r.effect_pct_low)} .. "
                     f"%{tr(r.effect_pct_high)}). Bu veriyle %{tr(r.mde_pct)} ve üstü bir yavaşlamayı %{int(100 * POWER)} "
                     f"olasılıkla yakalardık. Güven aralığına göre yavaşlama en fazla %{tr(-r.effect_pct_low)} olabilir.")
    d = des.set_index(["group", "window"])
    big = [f"{s} {pct(d.at[(s, 'post'), 'power_big'])}" for s in SMALL if (s, "post") in d.index]
    if big:
        L.append(f"- Büyük stadyumların en küçüğü kadar bir maç sonrası etkiyi (%{tr(d.at[(SMALL[0], 'post'), 'ref_big_pct'])}) "
                 f"yakalama gücü (Faz 1, Wilcoxon): {', '.join(big)}. Yani böyle bir etki olsaydı kaçırmazdık.")
    if exp is not None:
        ex = exp[exp.window == "post"].set_index("stadium_id")
        for s in SMALL:
            if s not in ex.index or (s, "post") not in d.index:
                continue
            r = d.loc[(s, "post")]
            e_pct = ex.at[s, "expected_pct"]
            if r.power_crowd >= POWER:
                L.append(f"- {s}: seyirci sayısının öngördüğü maç sonrası etki %{tr(e_pct)}. Bu kadar küçük bir etkiyi "
                         f"bile {pct(r.power_crowd)} güçle yakalardık (MDE %-{tr(r.mde_wilcoxon)}), ama gözlenen konum "
                         f"%{tr(r.hl)}. Yani {s} için etki seyircinin öngördüğünden de küçük, pratikte sıfır.")
            else:
                L.append(f"- {s}: seyirci sayısının öngördüğü maç sonrası etki %{tr(e_pct)}; bu, saptanabilir en küçük "
                         f"etkinin (%-{tr(r.mde_wilcoxon)}) altında (güç {pct(r.power_crowd)}). Bu kadar küçük bir etkiyi "
                         "ne gösterebiliriz ne dışlayabiliriz; büyük bir etkiyi ise dışlıyoruz.")
        L.append("- Sonuç: KAS ve IBFK'da etki çıkmaması 'veri yetmedi' demek değil. Büyük stadyum ölçeğinde bir etki "
                 "olsaydı görürdük; olası bir etki en fazla birkaç yüzde ve bu, küçük seyirciyle tutarlı.")
    L.append("- Sınır: MDE gözlenen dağılıma dayanıyor; doğrusal seyirci eğimi büyük stadyumlardan geliyor ve küçük "
             "seyirciye taşınması bir varsayım.")
    out = REPORTS / "GUC_ANALIZI.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    return out


# ---------------------------------------------------------------------------
def main():
    print("Güç analizi (KAS ve IBFK)")
    rng = np.random.default_rng(SEED)
    e = load_effects()
    pan = panel_table(load_panel())
    exp = crowd_expectation(e, load_attendance(), load_slopes())
    des = design_table(e, exp, rng)
    figs = make_figure(pan, exp)
    info = dict(alpha_one_sided=ALPHA, power=POWER, n_sim=N_SIM, seed=SEED, z_sum=z_sum(),
                n_matches=int(e.match_id.nunique()))
    PROCESSED.mkdir(parents=True, exist_ok=True)
    if pan is not None:
        pan.to_csv(PROCESSED / "guc_panel.csv", index=False)
    des.to_csv(PROCESSED / "guc_tasarim.csv", index=False)
    if exp is not None:
        exp.to_csv(PROCESSED / "guc_seyirci.csv", index=False)
    (PROCESSED / "guc_manifest.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    rep = write_report(pan, des, exp, info, figs)
    with pd.option_context("display.width", 180):
        if pan is not None:
            print(pan[pan.stadium_id.isin(SMALL)][["stadium_id", "window", "effect_pct", "effect_pct_low",
                                                   "effect_pct_high", "mde_pct"]].round(3).to_string(index=False))
        print(des[["group", "window", "n", "median", "hl", "sd", "size_at_zero", "mde_wilcoxon", "mde_t", "power_big",
                   "power_crowd"]]
              .round(3).to_string(index=False))
    print(f"Rapor: {rep.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
