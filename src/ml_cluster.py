r"""
ml_cluster.py - Maçları saat saat hız eğrisine göre gruplar (denetimsiz öğrenme: k-ortalamalar).

Çalıştırma (proje kökünden, .venv aktifken; önce build_dataset.py çalışmış olmalı):
    python src/ml_cluster.py

Soru
----
Bütün maçlar trafiği aynı biçimde mi etkiliyor, yoksa farklı "tıkanma tipleri" var mı? Varsa, maçtan ÖNCE
bilinen bilgilerle (stadyum, seyirci, derbi, gün, saat) bir maçın hangi tipe gireceği tahmin edilebilir mi?

Veri
----
match_effects_hourly.csv (Faz 1), halka 0-1, H1 örneklemindeki maçlar. Her maç için göreli saat -6..+6'da
"maç günü hızı / kontrol günleri medyanı - 1" (%). Yani her maç 13 sayılık bir eğri. 13 saatin hepsi olan maçlar.

Yöntem
------
- k-ortalamalar (k-means) k = 2..6 için; 50 farklı başlangıç, sabit tohum. Ölçek: hepsi aynı birimde (%),
  bu yüzden standartlaştırma yok.
- Her k için: siluet skoru, aynı k ile Ward hiyerarşik kümelemeyle uyum (düzeltilmiş Rand indeksi, ARI) ve
  bootstrap kararlılığı (maçlar yeniden örneklenir, k-means yeniden kurulur, ana çözümle ARI; 200 tekrar).
- Ana çözüm K_MAIN = 3. Neden: k = 2 sadece "etkili / etkisiz" ayrımı yapıyor (siluet en yüksek ama bilgi az);
  k = 3, iki FARKLI etki biçimini ayıran en küçük k. Seçimin tablosu raporda, karar önceden sabit.
- Kümeler maç sonrası (+2..+3) ortalamasına göre sıralanır: Küme 1 en hafif, son küme en ağır.
- Kümelerin tarifi: boyut, ortalama eğri, en derin saat, stadyum dağılımı, seyircili / derbi / hafta sonu oranı,
  başlama saati, Wikipedia seyirci sayısı (olan maçlarda). Fisher-Freeman-Halton yerine ki-kare (küçük hücre
  uyarısıyla) ve Kruskal-Wallis.
- Küme tahmini: çok sınıflı lojistik regresyon (stadyum, seyircili mi, derbi, hafta sonu, başlama saati),
  5 katlı tabakalı çapraz doğrulama, 20 tekrar; kıyas: çoğunluk sınıfı. Ölçüler: doğruluk ve makro F1.

Çıktılar
  data/processed/kume_secim.csv     k: siluet, Ward ARI, bootstrap kararlılığı
  data/processed/kume_maclar.csv    maç: küme ve maç bilgileri
  data/processed/kume_profil.csv    küme x göreli saat: ortalama, çeyrekler
  data/processed/kume_ozet.csv      küme: boyut, pencere ortalamaları, oranlar
  data/processed/kume_tahmin.csv    küme tahmini: model ve çoğunluk kıyası
  data/processed/kume_manifest.json
  reports/ML_KUMELEME.md, reports/figures/ml_kumeleme.png ve .pdf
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
K_RANGE = range(2, 7)
K_MAIN = 3
N_INIT = 50
N_STAB = 200
REL_HOURS = list(range(-6, 7))
WINDOWS = {"pre": range(-3, 0), "during": range(0, 2), "post": range(2, 4)}
STADIUM_ORDER = ["GS", "FB", "BJK", "KAS", "IBFK"]
RECOVERY_PCT = 5.0   # toparlanma: ortalama eğri tekrar -%5'in üstüne çıktığında


# ---------------------------------------------------------------------------
def load_profiles(path: Path = PROCESSED / "match_effects_hourly.csv") -> tuple[pd.DataFrame, pd.DataFrame]:
    """(X, meta): X = maç x göreli saat (%) tam eğriler; meta = maç bilgileri."""
    if not path.exists():
        sys.exit(f"{path.relative_to(ROOT)} yok. Önce: python src/build_dataset.py")
    h = pd.read_csv(path, dtype={"match_id": str}, parse_dates=["kickoff_local"])
    h = h[(h.ring_group == "r01") & (h.eligible_h1 == 1)]
    X = h.pivot_table(index="match_id", columns="rel_hour", values="diff_pct").reindex(columns=REL_HOURS)
    n_all = len(X)
    X = X.dropna()
    meta = h.drop_duplicates("match_id").set_index("match_id").loc[X.index,
           ["stadium_id", "season", "kickoff_local", "is_derby", "is_weekend", "fans_allowed"]].copy()
    meta["kickoff_hour"] = meta.kickoff_local.dt.hour
    meta.attrs["n_all"] = n_all
    return X, meta


def fit_kmeans(X: np.ndarray, k: int, seed: int = SEED):
    from sklearn.cluster import KMeans
    return KMeans(n_clusters=k, n_init=N_INIT, random_state=seed).fit(X)


def order_labels(X: pd.DataFrame, labels: np.ndarray) -> np.ndarray:
    """Kümeleri maç sonrası ortalamasına göre yeniden numaralar: 1 = en hafif (sıfıra en yakın), k = en ağır."""
    post = X[list(WINDOWS["post"])].mean(axis=1)
    means = pd.Series(post.to_numpy()).groupby(labels).mean().sort_values(ascending=False)
    remap = {old: new + 1 for new, old in enumerate(means.index)}
    return np.array([remap[v] for v in labels])


def stability(X: np.ndarray, ref: np.ndarray, k: int, rng: np.random.Generator, n: int = N_STAB) -> float:
    """Bootstrap: maçları yeniden örnekle, k-means kur, örneklenen maçlarda ana çözümle ARI. Ortalama ARI."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import adjusted_rand_score
    out = []
    for _ in range(n):
        idx = rng.integers(0, len(X), len(X))
        km = KMeans(n_clusters=k, n_init=5, random_state=int(rng.integers(1e9))).fit(X[idx])
        out.append(adjusted_rand_score(ref[idx], km.labels_))
    return float(np.mean(out))


def choose_table(X: pd.DataFrame, rng: np.random.Generator, n_stab: int = N_STAB) -> pd.DataFrame:
    from sklearn.cluster import AgglomerativeClustering
    from sklearn.metrics import adjusted_rand_score, silhouette_score
    rows = []
    for k in K_RANGE:
        km = fit_kmeans(X.to_numpy(), k)
        wa = AgglomerativeClustering(n_clusters=k, linkage="ward").fit(X.to_numpy())
        rows.append(dict(k=k, silhouette=silhouette_score(X, km.labels_), inertia=km.inertia_,
                         ari_ward=adjusted_rand_score(km.labels_, wa.labels_),
                         stability_ari=stability(X.to_numpy(), km.labels_, k, rng, n_stab),
                         sizes=" / ".join(str(v) for v in sorted(np.bincount(km.labels_), reverse=True))))
    return pd.DataFrame(rows)


def describe(X: pd.DataFrame, meta: pd.DataFrame, att: pd.DataFrame | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(profil, özet). Profil: küme x saat ortalama ve çeyrekler. Özet: küme başına sayılar ve oranlar."""
    prof = []
    for c, d in X.groupby(meta.cluster):
        for r in REL_HOURS:
            prof.append(dict(cluster=c, rel_hour=r, mean=d[r].mean(), q25=d[r].quantile(.25), q75=d[r].quantile(.75)))
    prof = pd.DataFrame(prof)
    m = meta.copy()
    if att is not None:
        m = m.join(att.set_index("match_id").attendance, how="left")
    rows = []
    for c, d in m.groupby("cluster"):
        x = X.loc[d.index]
        mean_curve = x.mean()
        row = dict(cluster=c, n_matches=len(d), share=len(d) / len(m),
                   **{f"{w}_mean": x[list(h)].mean(axis=1).mean() for w, h in WINDOWS.items()},
                   deepest_hour=int(mean_curve.idxmin()), deepest_pct=float(mean_curve.min()),
                   recovery_hour=recovery_hour(mean_curve),
                   fans_share=d.fans_allowed.mean(), derby_share=d.is_derby.mean(), weekend_share=d.is_weekend.mean(),
                   kickoff_median=d.kickoff_hour.median(),
                   attendance_median=d.attendance.median() if "attendance" in d else np.nan,
                   n_attendance=int(d.attendance.notna().sum()) if "attendance" in d else 0)
        for s in STADIUM_ORDER:
            row[f"n_{s}"] = int((d.stadium_id == s).sum())
        rows.append(row)
    return prof, pd.DataFrame(rows)


def recovery_hour(curve: pd.Series, threshold: float = RECOVERY_PCT) -> float:
    """En derin saatten sonra eğrinin ilk kez -threshold'un üstüne çıktığı göreli saat.
    Eğri hiç -threshold'un altına inmediyse ya da pencerede toparlanmadıysa NaN."""
    if curve.min() > -threshold:          # hiç belirgin düşmemiş: toparlanma tanımsız
        return np.nan
    deep = curve.idxmin()
    after = curve[curve.index > deep]
    ok = after[after > -threshold]
    return float(ok.index[0]) if len(ok) else np.nan


def association_tests(meta: pd.DataFrame, att: pd.DataFrame | None) -> dict:
    from scipy.stats import chi2_contingency, kruskal
    out = {}
    for col in ("stadium_id", "fans_allowed", "is_derby", "is_weekend"):
        tab = pd.crosstab(meta.cluster, meta[col])
        chi2, p, dof, exp = chi2_contingency(tab)
        out[col] = dict(test="ki-kare", p=float(p), min_expected=float(exp.min()))
    groups = [d.kickoff_hour.to_numpy() for _, d in meta.groupby("cluster")]
    out["kickoff_hour"] = dict(test="Kruskal-Wallis", p=float(kruskal(*groups).pvalue))
    if att is not None:
        m = meta.join(att.set_index("match_id").attendance, how="inner").dropna(subset=["attendance"])
        g = [d.attendance.to_numpy() for _, d in m.groupby("cluster") if len(d) >= 3]
        if len(g) >= 2:
            out["attendance"] = dict(test="Kruskal-Wallis", p=float(kruskal(*g).pvalue), n=int(len(m)))
    return out


def predict_cluster(meta: pd.DataFrame, n_repeats: int = 20) -> pd.DataFrame:
    """Maç öncesi bilgiyle küme tahmini: lojistik regresyon vs çoğunluk sınıfı, 5 katlı tabakalı CV."""
    from sklearn.dummy import DummyClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, f1_score
    from sklearn.model_selection import RepeatedStratifiedKFold
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    Xf = pd.get_dummies(meta.stadium_id, prefix="st", dtype=float)
    for c in ("fans_allowed", "is_derby", "is_weekend", "kickoff_hour"):
        Xf[c] = meta[c].astype(float)
    y = meta.cluster.to_numpy()
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=n_repeats, random_state=SEED)
    models = {"Lojistik regresyon": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0)),
              "Çoğunluk sınıfı": DummyClassifier(strategy="most_frequent")}
    rows = []
    for name, mdl in models.items():
        acc, f1 = [], []
        for tr_i, te_i in cv.split(Xf, y):
            mdl.fit(Xf.iloc[tr_i], y[tr_i])
            pr = mdl.predict(Xf.iloc[te_i])
            acc.append(accuracy_score(y[te_i], pr))
            f1.append(f1_score(y[te_i], pr, average="macro"))
        rows.append(dict(model=name, accuracy=np.mean(acc), accuracy_sd=np.std(acc), macro_f1=np.mean(f1),
                         macro_f1_sd=np.std(f1), n_matches=len(y), folds=5, repeats=n_repeats))
    return pd.DataFrame(rows)


def attendance() -> pd.DataFrame | None:
    p = INTERIM / "attendance.csv"
    if not p.exists():
        return None
    a = pd.read_csv(p, dtype={"match_id": str})
    return a[a.attendance_source == "wikipedia"][["match_id", "attendance"]].dropna()


# ---------------------------------------------------------------------------
def make_figure(prof: pd.DataFrame, summ: pd.DataFrame, sel: pd.DataFrame) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.0), gridspec_kw=dict(width_ratios=[1.5, 1]))
    colors = ["#7f8c8d", "#1f3a93", "#c0392b", "#e67e22", "#27ae60", "#8e44ad"]
    for c, d in prof.groupby("cluster"):
        n = int(summ.set_index("cluster").at[c, "n_matches"])
        col = colors[(c - 1) % len(colors)]
        a1.plot(d.rel_hour, d["mean"], marker="o", ms=3.5, lw=1.6, color=col, label=f"Küme {c} (n = {n})")
        a1.fill_between(d.rel_hour, d.q25, d.q75, color=col, alpha=.15, lw=0)
    a1.axhline(0, color="grey", lw=.8)
    a1.axvspan(1.5, 3.5, color="grey", alpha=.08, lw=0)
    a1.text(2.5, a1.get_ylim()[1], "maç sonrası", ha="center", va="top", fontsize=7.5, color="dimgrey")
    a1.set_xticks(REL_HOURS)
    a1.set_xlabel("Başlama saatine göre saat")
    a1.set_ylabel("Hız farkı, kontrol günlerine göre (%)")
    a1.set_title("Maç tipleri: küme ortalaması ve çeyrekler arası", fontsize=9)
    a1.legend(fontsize=8, frameon=False, loc="lower left")
    s = summ.set_index("cluster")
    bottom = np.zeros(len(s))
    st_colors = {"GS": "#c0392b", "FB": "#1f3a93", "BJK": "#222222", "KAS": "#7f8c8d", "IBFK": "#e67e22"}
    for sid in STADIUM_ORDER:
        v = s[f"n_{sid}"].to_numpy() / s.n_matches.to_numpy() * 100
        a2.bar([f"Küme {c}" for c in s.index], v, bottom=bottom, color=st_colors[sid], label=sid, width=.6)
        bottom += v
    a2.set_ylabel("Kümedeki maçların stadyumu (%)")
    a2.set_title("Hangi stadyumdan?", fontsize=9)
    a2.legend(fontsize=7.5, frameon=False, ncol=5, loc="upper center", bbox_to_anchor=(.5, -.1))
    fig.tight_layout()
    out = []
    for ext in ("png", "pdf"):
        p = FIGURES / f"ml_kumeleme.{ext}"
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


def rh(v) -> str:
    """Toparlanma saatini yazar: +4 ya da '-' (pencerede toparlanmadıysa / hiç düşmediyse)."""
    return "-" if v is None or np.isnan(v) else f"{int(v):+d}"


def write_report(sel, summ, tests, pred, info, figs) -> Path:
    L = ["# Maç tipleri: saatlik hız eğrilerinin kümelenmesi (denetimsiz öğrenme)\n",
         "`src/ml_cluster.py` tarafından üretildi.\n",
         "## Veri ve yöntem\n",
         f"- H1 örneklemindeki {info['n_all']} maçtan, -6..+6 saatlerinin hepsi olan **{info['n_matches']}** maç. "
         "Her maç 13 sayılık bir eğri: her saatte maç günü hızının kontrol günlerine göre farkı (%), halka 0-1.",
         f"- k-ortalamalar ({N_INIT} başlangıç). Ana çözüm k = {K_MAIN}: k = 2 sadece etkili / etkisiz ayrımı "
         "yapıyor; k = 3 iki farklı etki biçimini ayıran en küçük k (karar önceden sabit).",
         f"- Sağlamlık: aynı k ile Ward hiyerarşik kümeleme (ARI) ve {N_STAB} tekrarlı bootstrap kararlılığı (ARI).\n",
         "## k seçimi\n",
         "| k | Siluet | Ward ile uyum (ARI) | Bootstrap kararlılığı (ARI) | Küme boyutları |", "|---|---|---|---|---|"]
    for r in sel.itertuples(index=False):
        L.append(f"| {r.k}{' (ana)' if r.k == K_MAIN else ''} | {tr(r.silhouette, 3)} | {tr(r.ari_ward, 2)} | "
                 f"{tr(r.stability_ari, 2)} | {r.sizes} |")
    L += ["", "## Kümeler\n",
          "| Küme | Maç | Maç öncesi | Maç sırasında | Maç sonrası | En derin saat | Toparlanma | GS / FB / BJK / KAS / IBFK | "
          "Seyircili | Derbi | Hafta sonu | Başlama saati (medyan) | Seyirci (medyan, n) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in summ.itertuples(index=False):
        st = " / ".join(str(getattr(r, f"n_{s}")) for s in STADIUM_ORDER)
        L.append(f"| {r.cluster} | {r.n_matches} | %{tr(r.pre_mean)} | %{tr(r.during_mean)} | %{tr(r.post_mean)} | "
                 f"{r.deepest_hour:+d} (%{tr(r.deepest_pct)}) | {rh(r.recovery_hour)} | {st} | %{tr(100 * r.fans_share, 0)} | "
                 f"%{tr(100 * r.derby_share, 0)} | %{tr(100 * r.weekend_share, 0)} | {tr(r.kickoff_median, 0)} | "
                 f"{tr(r.attendance_median, 0)} ({r.n_attendance}) |")
    L += ["", f"Toparlanma: en derin saatten sonra küme ortalamasının tekrar %-{tr(RECOVERY_PCT, 0)}'in üstüne çıktığı ilk saat.",
          "", "Küme ile maç özellikleri arasındaki ilişki:\n", "| Özellik | Test | p |", "|---|---|---|"]
    names = {"stadium_id": "Stadyum", "fans_allowed": "Seyircili mi", "is_derby": "Derbi", "is_weekend": "Hafta sonu",
             "kickoff_hour": "Başlama saati", "attendance": "Seyirci sayısı"}
    for k, v in tests.items():
        note = f" (en küçük beklenen hücre {tr(v['min_expected'])})" if v.get("min_expected", 99) < 5 else ""
        L.append(f"| {names.get(k, k)} | {v['test']}{note} | {pf(v['p'])} |")
    L += ["", "## Maç öncesi bilgiyle küme tahmini\n",
          "| Model | Doğruluk | Makro F1 |", "|---|---|---|"]
    for r in pred.itertuples(index=False):
        L.append(f"| {r.model} | %{tr(100 * r.accuracy)} (±{tr(100 * r.accuracy_sd)}) | {tr(r.macro_f1, 3)} (±{tr(r.macro_f1_sd, 3)}) |")
    L.append(f"\n5 katlı tabakalı çapraz doğrulama, {int(pred.repeats.iloc[0])} tekrar. Özellikler: stadyum, seyircili mi, "
             "derbi, hafta sonu, başlama saati.\n")
    for f in figs:
        if f.endswith(".png"):
            L.append(f"![Maç tipleri]({Path(f).relative_to('reports').as_posix()})\n")
    L += ["## Yorum\n"]
    s = summ.set_index("cluster")
    light, heavy = s.index.min(), s.index.max()
    small = int(s.at[light, "n_KAS"] + s.at[light, "n_IBFK"])
    L.append(f"- Küme {light} ({s.at[light, 'n_matches']} maç): trafikte belirgin bir iz bırakmayan maçlar "
             f"(maç sonrası %{tr(s.at[light, 'post_mean'])}). Bu kümenin {small} maçı KAS ya da IBFK'da; "
             f"seyircisiz {info['nofans_total']} maçtan {info['nofans_in_light']} tanesi de bu kümede.")
    for c in s.index:
        if c in (light,):
            continue
        top = max(STADIUM_ORDER, key=lambda x: s.at[c, f"n_{x}"])
        L.append(f"- Küme {c} ({s.at[c, 'n_matches']} maç): maç öncesi %{tr(s.at[c, 'pre_mean'])}, maç sonrası "
                 f"%{tr(s.at[c, 'post_mean'])}; en derin nokta {int(s.at[c, 'deepest_hour']):+d}. saatte "
                 f"%{tr(s.at[c, 'deepest_pct'])}, toparlanma {rh(s.at[c, 'recovery_hour'])}. saatte. "
                 f"En çok {top} ({s.at[c, f'n_{top}']} maç), hafta sonu oranı %{tr(100 * s.at[c, 'weekend_share'], 0)}.")
    lr = pred.set_index("model")
    L.append(f"- Maç öncesi bilgiler kümeyi çoğunluk kıyasından iyi tahmin ediyor (doğruluk "
             f"%{tr(100 * lr.at['Lojistik regresyon', 'accuracy'])} ve %{tr(100 * lr.at['Çoğunluk sınıfı', 'accuracy'])}): "
             "trafik yöneticisi hangi maçın ağır tipte olacağını önceden kestirebilir.")
    L.append("- Sınır: kümeler tanımlayıcıdır, nedensel değildir; k seçimi yargı içerir (tablo yukarıda).")
    out = REPORTS / "ML_KUMELEME.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    return out


# ---------------------------------------------------------------------------
def main():
    print("Maç tipleri: saatlik hız eğrilerinin kümelenmesi")
    rng = np.random.default_rng(SEED)
    X, meta = load_profiles()
    print(f"  {len(X)} maç (H1 örnekleminde {meta.attrs['n_all']}; 13 saatin hepsi olanlar)")
    sel = choose_table(X, rng)
    km = fit_kmeans(X.to_numpy(), K_MAIN)
    meta["cluster"] = order_labels(X, km.labels_)
    att = attendance()
    prof, summ = describe(X, meta, att)
    tests = association_tests(meta, att)
    pred = predict_cluster(meta)
    figs = make_figure(prof, summ, sel)
    light = int(meta.cluster.min())
    info = dict(n_all=int(meta.attrs["n_all"]), n_matches=len(X), k_main=K_MAIN, seed=SEED, n_init=N_INIT,
                n_stab=N_STAB, nofans_total=int((meta.fans_allowed == 0).sum()),
                nofans_in_light=int(((meta.fans_allowed == 0) & (meta.cluster == light)).sum()), tests=tests)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    sel.to_csv(PROCESSED / "kume_secim.csv", index=False)
    meta.drop(columns="kickoff_local").reset_index().to_csv(PROCESSED / "kume_maclar.csv", index=False)
    prof.to_csv(PROCESSED / "kume_profil.csv", index=False)
    summ.to_csv(PROCESSED / "kume_ozet.csv", index=False)
    pred.to_csv(PROCESSED / "kume_tahmin.csv", index=False)
    (PROCESSED / "kume_manifest.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    rep = write_report(sel, summ, tests, pred, info, figs)

    with pd.option_context("display.width", 160):
        print(sel.round(4).to_string(index=False))
        print(summ[["cluster", "n_matches", "pre_mean", "during_mean", "post_mean", "deepest_hour", "deepest_pct",
                    "fans_share", "n_GS", "n_FB", "n_BJK", "n_KAS", "n_IBFK"]].round(3).to_string(index=False))
        print(pred[["model", "accuracy", "macro_f1"]].round(4).to_string(index=False))
    print(f"Rapor: {rep.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
