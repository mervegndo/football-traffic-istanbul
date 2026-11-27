r"""
ml_conformal.py - LightGBM hız tahminlerine "conformal" tahmin aralıkları ekler ve gerçekten tuttuklarını test eder.

Çalıştırma (proje kökünden, .venv aktifken; önce ml_predict.py çalışmış olmalı):
    python src/ml_conformal.py

Soru
----
Bir trafik yöneticisi tek bir tahmin değil, bir aralık ister: "maç sonrası saatte hız %90 olasılıkla 18 ile 31 km/s
arasında olur". Bu aralıklar gerçekten %90 tutuyor mu? Özellikle maç saatlerinde, yani en çok gerektiği yerde?

Yöntem: bölünmüş (split) conformal tahmin
-----------------------------------------
- ml_predict.py iki test yılı için tahmin üretti: Kat 1 (2023; model 2020-2022 ile eğitildi) ve Kat 2
  (2024 - Ocak 2025; model 2020-2023 ile eğitildi). İki katta da tahminler modelin görmediği bir yıla ait.
- Kalibrasyon = Kat 1, test = Kat 2. Kat 1'deki mutlak hatalardan |gerçek - tahmin| bir eşik q bulunur;
  Kat 2'de aralık = tahmin +- q. Eşik, n kalibrasyon hatasının ceil((n+1)(1-alfa))'ıncı küçüğü
  (sonlu örneklem düzeltmesi). Veriler "değiştirilebilir" ise aralık en az %(1-alfa) tutar.
- Dört yöntem:
    1. Standart, maç bilgisi yok   : pred_MLB, bütün saatler için tek q
    2. Standart, maç bilgisi var   : pred_MLM, bütün saatler için tek q
    3. Mondrian, maç bilgisi yok   : pred_MLB, her stadyum x {maç penceresi, normal saat} için ayrı q
    4. Mondrian, maç bilgisi var   : pred_MLM, aynı gruplar (ANA YÖNTEM)
  "Mondrian" = grup koşullu conformal: her grup kendi hatalarıyla kalibre edilir, böylece kapsama grup içinde de
  tutar. Maç penceresi = kendi stadyumunda maç, göreli saat -3..+3.
- Değerlendirme (Kat 2): kapsama (aralığın gerçek değeri içerdiği saatlerin oranı) ve ortalama aralık genişliği
  (2q, km/s); tüm saatler, normal saatler, maç penceresi, maç sonrası (+2..+3) ve stadyum bazında maç penceresi.
  Alfa = 0,2 / 0,1 / 0,05 (aralık %80 / %90 / %95); ana alfa 0,1.
- Maç düzeyi: maç sonrası iki saatin ortalama hızı için aynı yöntem (stadyum bazında q, Kat 1 maçlarıyla).
  Tahmini yavaşlama = pred_MLM - pred_MLB; aralığı +- q (aynı q, çünkü gerçek yavaşlama - tahmini yavaşlama
  = gerçek - pred_MLM). Kalibrasyonda stadyum başına 13-19 maç var, bu yüzden aralıklar temkinli (geniş).

Sınırlar: saatlik hatalar birbirine bağlı (ardışık saatler); conformal garanti tek tek saatler için ortalama
kapsama verir. Kat 2'nin hataları Kat 1'den küçükse (model daha fazla veriyle eğitildi) kapsama %90'ın
üstüne çıkar, yani aralıklar biraz temkinli olur.

Çıktılar
  data/processed/conformal_kapsama.csv  yöntem x alfa x grup: n, kapsama, ortalama genişlik
  data/processed/conformal_esikler.csv  yöntem x alfa x (stadyum, grup): kalibrasyon n ve q
  data/processed/conformal_mac.csv      Kat 2 maçları: maç sonrası tahmini/gerçek yavaşlama, %90 aralık
  data/processed/conformal_manifest.json
  reports/CONFORMAL_ARALIKLAR.md, reports/figures/conformal_araliklar.png ve .pdf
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
ALPHAS = (0.2, 0.1, 0.05)
ALPHA_MAIN = 0.1
WINDOW_REL = range(-3, 4)
POST_REL = range(2, 4)
STADIUM_ORDER = ["GS", "FB", "BJK", "KAS", "IBFK"]
METHODS = {  # ad: (tahmin sütunu, Mondrian grupları)
    "Standart, maç bilgisi yok": ("pred_MLB", None),
    "Standart, maç bilgisi var": ("pred_MLM", None),
    "Mondrian, maç bilgisi yok": ("pred_MLB", ["stadium_id", "grp"]),
    "Mondrian, maç bilgisi var": ("pred_MLM", ["stadium_id", "grp"]),
}
MAIN_METHOD = "Mondrian, maç bilgisi var"
GROUP_TR = {"mac": "maç penceresi", "normal": "normal saat"}


# ---------------------------------------------------------------------------
def load(path: Path = PROCESSED / "ml_predictions.csv") -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """(kalibrasyon, test, bilgi). Katlar tarihe göre sıralanır: ilki kalibrasyon, ikincisi test."""
    if not path.exists():
        sys.exit(f"{path.relative_to(ROOT)} yok. Önce: python src/ml_predict.py")
    p = pd.read_csv(path, dtype={"match_id": str}, parse_dates=["datetime_local"])
    p = p.dropna(subset=["speed", "pred_MLB", "pred_MLM"]).copy()
    own = (p.match_here == 1) & (p.own_stadium == 1)
    p["grp"] = np.where(own & p.rel_hour.isin(list(WINDOW_REL)), "mac", "normal")
    p["post"] = own & p.rel_hour.isin(list(POST_REL))
    folds = p.groupby("fold").datetime_local.min().sort_values().index.tolist()
    if len(folds) != 2:
        sys.exit(f"ml_predictions.csv'de 2 kat bekleniyordu, {len(folds)} var.")
    cal, test = p[p.fold == folds[0]].copy(), p[p.fold == folds[1]].copy()
    return cal, test, dict(calibration_fold=folds[0], test_fold=folds[1], n_cal=len(cal), n_test=len(test))


def conformal_q(scores, alpha: float) -> float:
    """Sonlu örneklem düzeltmeli conformal eşik: ceil((n+1)(1-alfa))'ıncı küçük skor (n yetmezse sonsuz)."""
    s = np.sort(np.asarray(scores, dtype=float))
    n = len(s)
    k = int(np.ceil((n + 1) * (1 - alpha)))
    return float(s[k - 1]) if 1 <= k <= n else float("inf")


def thresholds(cal: pd.DataFrame, pred: str, by: list[str] | None, alpha: float) -> pd.DataFrame:
    """Kalibrasyondan q tablosu: by None ise tek satır, değilse grup başına bir satır."""
    score = (cal.speed - cal[pred]).abs()
    if by is None:
        return pd.DataFrame([dict(n_cal=len(score), q=conformal_q(score, alpha))])
    rows = []
    for key, s in score.groupby([cal[c] for c in by]):
        key = key if isinstance(key, tuple) else (key,)
        rows.append({**dict(zip(by, key)), "n_cal": len(s), "q": conformal_q(s, alpha)})
    return pd.DataFrame(rows)


def apply_q(test: pd.DataFrame, th: pd.DataFrame, by: list[str] | None) -> np.ndarray:
    """Her test satırına q atar. Kalibrasyonda olmayan grup NaN alır ve değerlendirmede dışarıda kalır."""
    if by is None:
        return np.full(len(test), th.q.iloc[0])
    m = test[by].merge(th, on=by, how="left")
    return m.q.to_numpy()


def evaluate(test: pd.DataFrame, pred: str, q: np.ndarray) -> list[dict]:
    """Kapsama ve ortalama genişlik: genel gruplar + stadyum bazında maç penceresi."""
    err = (test.speed - test[pred]).abs().to_numpy()
    cov = err <= q
    width = 2 * q
    masks = {"Tüm saatler": np.ones(len(test), bool), "Normal saatler": (test.grp == "normal").to_numpy(),
             "Maç penceresi (-3..+3)": (test.grp == "mac").to_numpy(), "Maç sonrası (+2..+3)": test.post.to_numpy()}
    for s in STADIUM_ORDER:
        masks[f"Maç penceresi, {s}"] = ((test.grp == "mac") & (test.stadium_id == s)).to_numpy()
    rows = []
    for g, mk in masks.items():
        ok = mk & np.isfinite(q)
        rows.append(dict(group=g, n=int(mk.sum()), coverage=float(cov[ok].mean()) if ok.any() else np.nan,
                         mean_width=float(width[ok].mean()) if ok.any() else np.nan))
    return rows


def run_hourly(cal: pd.DataFrame, test: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    cov_rows, th_rows = [], []
    for name, (pred, by) in METHODS.items():
        for a in ALPHAS:
            th = thresholds(cal, pred, by, a)
            q = apply_q(test, th, by)
            for r in evaluate(test, pred, q):
                cov_rows.append(dict(method=name, alpha=a, level=1 - a, **r))
            th_rows += [dict(method=name, alpha=a, **r) for r in th.to_dict("records")]
    return pd.DataFrame(cov_rows), pd.DataFrame(th_rows)


def match_level(cal: pd.DataFrame, test: pd.DataFrame, alpha: float = ALPHA_MAIN) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Maç sonrası (+2..+3) ortalaması için stadyum bazında conformal aralık. (Kat 2 maçları, stadyum özeti)."""
    def per_match(d):
        w = d[d.post]
        m = w.groupby(["match_id", "stadium_id"]).agg(n=("speed", "size"), speed=("speed", "mean"),
                                                     mlm=("pred_MLM", "mean"), mlb=("pred_MLB", "mean")).reset_index()
        m = m[m.n == len(POST_REL)].copy()
        m["pred_slow"] = m.mlm - m.mlb
        m["actual_slow"] = m.speed - m.mlb
        m["score"] = (m.speed - m.mlm).abs()
        return m
    mc, mt = per_match(cal), per_match(test)
    q = {s: conformal_q(g.score, alpha) for s, g in mc.groupby("stadium_id")}
    ncal = mc.groupby("stadium_id").size().to_dict()
    mt["q"] = mt.stadium_id.map(q)
    mt["lo"], mt["hi"] = mt.pred_slow - mt.q, mt.pred_slow + mt.q
    mt["covered"] = mt.score <= mt.q
    mt["excludes_zero"] = mt.hi < 0
    rows = []
    for s in STADIUM_ORDER:
        g = mt[mt.stadium_id == s]
        if len(g) == 0:
            continue
        rows.append(dict(stadium_id=s, n_cal=int(ncal.get(s, 0)), n_test=len(g), q=q.get(s, np.nan),
                         coverage=g.covered.mean(), pred_slow_mean=g.pred_slow.mean(),
                         actual_slow_mean=g.actual_slow.mean(), share_excludes_zero=g.excludes_zero.mean()))
    return mt.drop(columns=["n"]), pd.DataFrame(rows)


def example_match(test: pd.DataFrame, mt: pd.DataFrame, stadium: str = "GS") -> str | None:
    """Şekildeki örnek: o stadyumun Kat 2 maçlarından, gerçek maç sonrası yavaşlaması medyana en yakın olan."""
    g = mt[mt.stadium_id == stadium]
    if g.empty:
        return None
    full = test[(test.match_id.isin(g.match_id)) & (test.own_stadium == 1)].groupby("match_id").rel_hour.nunique()
    g = g[g.match_id.isin(full[full >= 13].index)]
    if g.empty:
        return None
    med = g.actual_slow.median()
    return str(g.iloc[(g.actual_slow - med).abs().argsort().iloc[0]].match_id)


# ---------------------------------------------------------------------------
def make_figure(cov: pd.DataFrame, cal: pd.DataFrame, test: pd.DataFrame, ex_id: str | None) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.4), gridspec_kw=dict(width_ratios=[1.1, 1]))
    groups = ["Normal saatler", "Maç penceresi (-3..+3)", "Maç sonrası (+2..+3)"]
    c = cov[cov.alpha == ALPHA_MAIN]
    colors = ["#bdc3c7", "#7f8c8d", "#85a3d6", "#1f3a93"]
    w = .2
    x = np.arange(len(groups))
    for i, m in enumerate(METHODS):
        v = c[c.method == m].set_index("group").reindex(groups).coverage * 100
        a1.bar(x + (i - 1.5) * w, v, width=w, color=colors[i], label=m)
    a1.axhline(100 * (1 - ALPHA_MAIN), color="#c0392b", ls="--", lw=1)
    a1.set_xticks(x, ["Normal\nsaatler", "Maç penceresi\n(-3..+3)", "Maç sonrası\n(+2..+3)"])
    a1.set_ylim(0, 105)
    a1.set_ylabel("Kapsama, test yılı (%)")
    a1.set_title(f"%{int(100 * (1 - ALPHA_MAIN))} aralıklar gerçekten %{int(100 * (1 - ALPHA_MAIN))} tutuyor mu?",
                 fontsize=9)
    a1.legend(fontsize=7, frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(.5, -.2))
    if ex_id is not None:
        d = test[(test.match_id == ex_id) & (test.own_stadium == 1)].sort_values("rel_hour")
        mm = METHODS[MAIN_METHOD]
        th = thresholds(cal, mm[0], mm[1], ALPHA_MAIN)
        q = apply_q(d, th, mm[1])
        thb = thresholds(cal, "pred_MLB", None, ALPHA_MAIN)
        qb = apply_q(d, thb, None)
        a2.fill_between(d.rel_hour, d.pred_MLB - qb, d.pred_MLB + qb, color="#bdc3c7", alpha=.45, lw=0,
                        label="Maç bilgisi yok, standart aralık")
        a2.plot(d.rel_hour, d.pred_MLB, color="#7f8c8d", ls="--", lw=1.2)
        a2.fill_between(d.rel_hour, d.pred_MLM - q, d.pred_MLM + q, color="#1f3a93", alpha=.18, lw=0,
                        label="Maç bilgisi var, Mondrian aralık")
        a2.plot(d.rel_hour, d.pred_MLM, color="#1f3a93", lw=1.4)
        a2.plot(d.rel_hour, d.speed, color="black", marker="o", ms=3.5, lw=1.4, label="Gerçek hız")
        a2.axvspan(1.5, 3.5, color="grey", alpha=.08, lw=0)
        day = pd.Timestamp(d.datetime_local.iloc[0]).strftime("%d.%m.%Y")
        a2.set_title(f"Örnek: {d.stadium_id.iloc[0]} maçı, {day} (%{int(100 * (1 - ALPHA_MAIN))} aralık)", fontsize=9)
        a2.set_xticks(range(-6, 7))
        a2.set_xlabel("Başlama saatine göre saat")
        a2.set_ylabel("Ortalama hız, halka 0-1 (km/s)")
        a2.legend(fontsize=7, frameon=False, loc="lower left")
    fig.tight_layout()
    out = []
    for ext in ("png", "pdf"):
        p = FIGURES / f"conformal_araliklar.{ext}"
        fig.savefig(p, dpi=200)
        out.append(str(p.relative_to(ROOT)))
    plt.close(fig)
    return out


def tr(v, nd=1):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "-"
    return f"{v:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(v, nd=1):
    return "-" if v is None or (isinstance(v, float) and np.isnan(v)) else f"%{tr(100 * v, nd)}"


def write_report(cov, th, mt, ms, info, figs) -> Path:
    lv = int(100 * (1 - ALPHA_MAIN))
    c = cov[cov.alpha == ALPHA_MAIN].set_index(["method", "group"])
    L = ["# Conformal tahmin aralıkları: LightGBM tahminleri ne kadar güvenilir?\n",
         "`src/ml_conformal.py` tarafından üretildi.\n",
         "## Veri ve yöntem\n",
         f"- Kalibrasyon: {info['calibration_fold']} ({tr(info['n_cal'], 0)} saat). "
         f"Test: {info['test_fold']} ({tr(info['n_test'], 0)} saat). İki katta da tahminler modelin eğitimde "
         "görmediği bir yıla ait (ml_predict.py, kayan başlangıç).",
         "- Aralık = tahmin +- q. q, kalibrasyondaki mutlak hataların sonlu örneklem düzeltmeli yüzdeliği.",
         "- Standart: bütün saatler için tek q. Mondrian: her stadyum x {maç penceresi (-3..+3), normal saat} için "
         "ayrı q (grup koşullu conformal).",
         "- Maç bilgisi yok = pred_MLB, maç bilgisi var = pred_MLM (ikisi de LightGBM).\n",
         f"## Kapsama ve genişlik (%{lv} aralık, test yılı)\n",
         "| Yöntem | Normal saatler | Maç penceresi | Maç sonrası | Genişlik, normal (km/s) | Genişlik, maç penceresi (km/s) |",
         "|---|---|---|---|---|---|"]
    for m in METHODS:
        g = lambda grp, col: c.at[(m, grp), col]  # noqa: E731
        L.append(f"| {m}{' (ana)' if m == MAIN_METHOD else ''} | {pct(g('Normal saatler', 'coverage'))} | "
                 f"{pct(g('Maç penceresi (-3..+3)', 'coverage'))} | {pct(g('Maç sonrası (+2..+3)', 'coverage'))} | "
                 f"{tr(g('Normal saatler', 'mean_width'))} | {tr(g('Maç penceresi (-3..+3)', 'mean_width'))} |")
    n_mac = int(c.at[(MAIN_METHOD, "Maç penceresi (-3..+3)"), "n"])
    n_post = int(c.at[(MAIN_METHOD, "Maç sonrası (+2..+3)"), "n"])
    L.append(f"\nTest yılında maç penceresinde {n_mac}, maç sonrasında {n_post} saat var. Genişlik = 2q.\n")
    L += [f"### Stadyum bazında, maç penceresi (%{lv} aralık, ana yöntem)\n",
          "| Stadyum | Saat | Kapsama | Genişlik (km/s) | Standart, maç bilgisi yok: kapsama |", "|---|---|---|---|---|"]
    for s in STADIUM_ORDER:
        k = f"Maç penceresi, {s}"
        if (MAIN_METHOD, k) not in c.index:
            continue
        L.append(f"| {s} | {int(c.at[(MAIN_METHOD, k), 'n'])} | {pct(c.at[(MAIN_METHOD, k), 'coverage'])} | "
                 f"{tr(c.at[(MAIN_METHOD, k), 'mean_width'])} | {pct(c.at[('Standart, maç bilgisi yok', k), 'coverage'])} |")
    L += ["", "### Farklı güven düzeylerinde (ana yöntem)\n",
          "| Hedef | Tüm saatler | Maç penceresi | Maç sonrası |", "|---|---|---|---|"]
    cm = cov[cov.method == MAIN_METHOD].set_index(["alpha", "group"])
    for a in ALPHAS:
        L.append(f"| %{int(round(100 * (1 - a)))} | {pct(cm.at[(a, 'Tüm saatler'), 'coverage'])} | "
                 f"{pct(cm.at[(a, 'Maç penceresi (-3..+3)'), 'coverage'])} | {pct(cm.at[(a, 'Maç sonrası (+2..+3)'), 'coverage'])} |")
    L += ["", f"## Maç düzeyi: maç sonrası yavaşlama tahmini ve %{lv} aralığı\n",
          "| Stadyum | Kalibrasyon maçı | Test maçı | Aralık (+- km/s) | Kapsama | Tahmini yavaşlama (ort.) | "
          "Gerçek yavaşlama (ort.) | Aralığı tamamen sıfırın altında |", "|---|---|---|---|---|---|---|---|"]
    for r in ms.itertuples(index=False):
        L.append(f"| {r.stadium_id} | {r.n_cal} | {r.n_test} | {tr(r.q)} | {pct(r.coverage, 0)} | {tr(r.pred_slow_mean)} | "
                 f"{tr(r.actual_slow_mean)} | {pct(r.share_excludes_zero, 0)} |")
    L.append("\nYavaşlama km/s cinsinden, eksi = yavaşlama. Gerçek yavaşlama = gerçek hız - maç bilgisi olmayan tahmin.\n")
    for f in figs:
        if f.endswith(".png"):
            L.append(f"![Conformal aralıklar]({Path(f).relative_to('reports').as_posix()})\n")
    sb, sm, mm = "Standart, maç bilgisi yok", "Standart, maç bilgisi var", MAIN_METHOD
    mb = "Mondrian, maç bilgisi yok"
    L += ["## Yorum\n",
          f"- Maçı bilmeyen modelin standart aralıkları normal saatlerde tutuyor ({pct(c.at[(sb, 'Normal saatler'), 'coverage'])}) "
          f"ama maç sonrasında çöküyor ({pct(c.at[(sb, 'Maç sonrası (+2..+3)'), 'coverage'])}). Yani maç bilgisi "
          "olmadan verilen bir güven aralığı, tam da gerektiği saatlerde yanıltıcı.",
          f"- Maç bilgisi eklemek tek başına yetmiyor (maç sonrası {pct(c.at[(sm, 'Maç sonrası (+2..+3)'), 'coverage'])}). "
          "Maç saatleri normal saatlerden daha belirsiz; bunu ayrı kalibre etmek gerekiyor.",
          f"- Mondrian + maç bilgisi: kapsama normal saatlerde {pct(c.at[(mm, 'Normal saatler'), 'coverage'])}, "
          f"maç sonrasında {pct(c.at[(mm, 'Maç sonrası (+2..+3)'), 'coverage'])}. Maç penceresinde ortalama genişlik "
          f"{tr(c.at[(mm, 'Maç penceresi (-3..+3)'), 'mean_width'])} km/s; maç bilgisi olmayan Mondrian aralığı "
          f"{tr(c.at[(mb, 'Maç penceresi (-3..+3)'), 'mean_width'])} km/s. Maç bilgisi aralığı daraltıyor.",
          "- Stadyumlar arasında belirsizlik çok farklı (tablo): büyük stadyumlarda aralık geniş, küçüklerde dar.",
          "- Maç düzeyinde aralıklar geniş: kalibrasyonda stadyum başına sadece 13-19 maç var. Daha çok sezonla daralır.",
          "- Sınır: saatlik hatalar birbirine bağlı; garanti saat başına ortalama kapsama içindir. Test yılı kalibrasyon "
          "yılından biraz daha kolay (model daha çok veriyle eğitildi), bu yüzden kapsama hedefin biraz üstünde."]
    out = REPORTS / "CONFORMAL_ARALIKLAR.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    return out


# ---------------------------------------------------------------------------
def main():
    print("Conformal tahmin aralıkları (LightGBM)")
    cal, test, info = load()
    print(f"  kalibrasyon: {info['calibration_fold']} ({info['n_cal']} saat); test: {info['test_fold']} ({info['n_test']} saat)")
    cov, th = run_hourly(cal, test)
    mt, ms = match_level(cal, test)
    ex = example_match(test, mt)
    figs = make_figure(cov, cal, test, ex)
    info.update(alphas=list(ALPHAS), alpha_main=ALPHA_MAIN, main_method=MAIN_METHOD, example_match=ex,
                n_test_matches=int(len(mt)))
    PROCESSED.mkdir(parents=True, exist_ok=True)
    cov.to_csv(PROCESSED / "conformal_kapsama.csv", index=False)
    th.to_csv(PROCESSED / "conformal_esikler.csv", index=False)
    mt.to_csv(PROCESSED / "conformal_mac.csv", index=False)
    (PROCESSED / "conformal_manifest.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    rep = write_report(cov, th, mt, ms, info, figs)
    c = cov[(cov.alpha == ALPHA_MAIN) & cov.group.isin(["Normal saatler", "Maç penceresi (-3..+3)", "Maç sonrası (+2..+3)"])]
    with pd.option_context("display.width", 160):
        print(c.pivot(index="method", columns="group", values="coverage").round(4).to_string())
        print(c.pivot(index="method", columns="group", values="mean_width").round(3).to_string())
        print(ms.round(3).to_string(index=False))
    print(f"Rapor: {rep.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
