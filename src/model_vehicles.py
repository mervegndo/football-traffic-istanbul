"""
model_vehicles.py - Maç günü araç sayısı da değişiyor mu? (H1 modeli, ikinci sonuç değişkeni; keşifsel)

Çalıştırma (proje kökünden, .venv aktifken; model_h1.py'nin girdileri gerekir):
    python src/model_vehicles.py

Neden?
------
Hız düştüğünde bunun iki farklı açıklaması olabilir:
  (a) Talep artışı: maça gelen/giden araçlar yolu dolduruyor -> araç sayısı ARTAR, hız düşer.
  (b) Akışın tıkanması: yol kapamaları, polis önlemi, kapasitenin aşılması -> hız düşer, saatte geçen
      araç sayısı AZALABİLİR (trafik akım teorisindeki "temel diyagram": kapasite aşılınca akış azalır).
İBB verisindeki NUMBER_OF_VEHICLES ("ölçülen farklı araç sayısı") gerçek trafik hacmi değil, göreli bir
yoğunluk göstergesi (hocanın proje metni de bunu vurguluyor). Yine de yönü bize hangi açıklamanın baskın
olduğunu gösterebilir.

Yöntem
------
model_h1.py'nin AYNI örneklemi, AYNI kontrol günleri, AYNI sabit etkileri ve kontrol değişkenleri. Tek fark sonuç
değişkeni: log(araç sayısı). Hücre-saat eşleştirmesi hızla aynı (araç sayısı hızla aynı satırda geliyor), yani
iki model birebir aynı satırlarda kuruluyor. Hız modelinin sonucu da yan yana yazılıyor; M1 ile aynı çıkmalı
(maç sonrası -9,2455 %), bu bir kontrol.

Araç sayısı için önceden belirlenmiş bir yön yok: testler iki yönlü, üç pencere için Holm.

Çıktılar: data/processed/model_vehicles_*.csv, reports/figures/model_vehicles.png, reports/ARAC_SAYISI_RAPORU.md
"""
from __future__ import annotations

import argparse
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
import model_h1 as mh  # noqa: E402
from report_extensions import pfmt, tr  # noqa: E402
from report_model_h1 import BLUE, GRID, INK, INK2, ORANGE, ST_NAME, save, style  # noqa: E402

REPORTS = ROOT / "reports"
OUTCOMES = {"y": "Hız", "y_veh": "Araç sayısı"}


def load_with_vehicles() -> dict:
    """model_h1.load_inputs() + hücre tablosuna araç sayısı sütunu."""
    inp = mh.load_inputs()
    p = inp["panel"]
    keep = p[p.in_panel & (p.ring <= 2)][["stadium_id", "geohash", "ring"]]
    inp["cells"] = inp["tc"].merge(keep, on=["stadium_id", "geohash", "ring"], how="inner")[
        ["stadium_id", "geohash", "ring", "datetime_local", "avg_speed", "n_vehicles"]]
    return inp


def add_vehicle_outcome(x: pd.DataFrame) -> pd.DataFrame:
    x["y_veh"] = np.log(x.n_vehicles.clip(lower=1))
    return x


def window_models(x: pd.DataFrame) -> pd.DataFrame:
    out = []
    for y, label in OUTCOMES.items():
        res, terms = mh.run_window_model(x, y=y)
        t = mh.summarize_scenario(f"M1_{y}", x, res, terms, alternative="less" if y == "y" else "two-sided")
        t["outcome"] = label
        out.append(t)
    return pd.concat(out, ignore_index=True)


def event_study(main_m, controls, inp) -> pd.DataFrame:
    x = add_vehicle_outcome(mh.prepare(main_m, controls, inp, rel_hours=range(-6, 7)))
    terms = mh.hour_dummies(x)
    out = []
    for y, label in OUTCOMES.items():
        res = mh.fit_fe(x, terms + list(mh.COVARIATES), y=y, weights=mh.match_weights(x, "rel_hour"))
        t = mh.coef_table(res, terms)
        t["rel_hour"] = t.term.str.replace("MAC_h", "", regex=False).astype(int)
        t["outcome"] = label
        out.append(t)
    return pd.concat(out, ignore_index=True)


def stadium_models(x: pd.DataFrame) -> pd.DataFrame:
    mh.window_dummies(x)
    terms = []
    for s in mh.STADIUMS:
        for w in mh.WINDOWS:
            c = f"MAC_{w}@{s}"
            x[c] = x[f"MAC_{w}"] * (x.stadium_id == s)
            terms.append(c)
    out = []
    for y, label in OUTCOMES.items():
        res = mh.fit_fe(x, terms + list(mh.COVARIATES), y=y, weights=mh.match_weights(x, "window"))
        t = mh.coef_table(res, terms)
        t["window"] = t.term.str.extract(r"MAC_(\w+)@")[0]
        t["stadium_id"] = t.term.str.extract(r"@(\w+)$")[0]
        t["outcome"] = label
        out.append(t)
    return pd.concat(out, ignore_index=True)


# ---------------------------------------------------------------------------
# Şekil ve rapor
# ---------------------------------------------------------------------------
def make_figure(es: pd.DataFrame, st: pd.DataFrame) -> None:
    style()
    fig, axes = plt.subplots(1, 2, figsize=(13, 3.8), gridspec_kw={"width_ratios": [1.3, 1], "wspace": 0.45})
    ax = axes[0]
    ax.axhline(0, color=INK2, lw=1, ls="--")
    for label, color in [("Hız", BLUE), ("Araç sayısı", ORANGE)]:
        g = es[es.outcome == label].sort_values("rel_hour")
        ax.fill_between(g.rel_hour, g.effect_pct_low, g.effect_pct_high, color=color, alpha=.15, lw=0)
        ax.plot(g.rel_hour, g.effect_pct, color=color, lw=2, marker="o", ms=5, label=label)
    ax.set_xticks(range(-6, 7))
    ax.set_xlabel("Başlama saatine göre saat")
    ax.set_ylabel("Kontrol günlerine göre fark (%)")
    ax.set_title("Saat saat: hız ve araç sayısı", color=INK, fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", color=GRID, lw=.6)
    ax = axes[1]
    post = st[st.window == "post"]
    y = np.arange(len(mh.STADIUMS))[::-1]
    for off, (label, color) in zip([.18, -.18], [("Hız", BLUE), ("Araç sayısı", ORANGE)]):
        g = post[post.outcome == label].set_index("stadium_id").reindex(mh.STADIUMS)
        ax.barh(y + off, g.effect_pct, height=.34, color=color, label=label)
        ax.errorbar(g.effect_pct, y + off, xerr=[g.effect_pct - g.effect_pct_low, g.effect_pct_high - g.effect_pct],
                    fmt="none", ecolor=INK2, lw=1)
    ax.axvline(0, color=INK2, lw=1)
    ax.set_yticks(y, [ST_NAME[s] for s in mh.STADIUMS])
    ax.set_xlabel("Maç sonrası (+2..+3) fark (%)")
    ax.set_title("Stadyumlara göre, maç sonrası", color=INK, fontsize=10, loc="left")
    ax.grid(axis="x", color=GRID, lw=.6)
    save(fig, "model_vehicles")


def write_report(win: pd.DataFrame, es: pd.DataFrame, st: pd.DataFrame, manifest: dict) -> None:
    L = []
    add = L.append
    lab = {"pre": "Maç öncesi (−3..−1)", "during": "Maç sırası (0..+1)", "post": "Maç sonrası (+2..+3)"}
    v = win[win.outcome == "Araç sayısı"].set_index("window")
    s = win[win.outcome == "Hız"].set_index("window")
    vp, sp = v.loc["post"], s.loc["post"]

    add("# Maç günü araç sayısı (keşifsel)\n")
    add("Bu dosya `python src/model_vehicles.py` ile otomatik üretilir.\n")
    add("## 1. Kısa özet\n")
    n_rows = f"{manifest['n_rows']:,}".replace(",", ".")
    add(f"- Model, örneklem ve kontrol günleri M1 ile aynı ({manifest['n_matches']} maç, {n_rows} satır); "
        "yalnızca sonuç değişkeni log(araç sayısı).")
    add(f"- Kontrol: aynı tablodaki hız modeli maç sonrası {tr(sp.effect_pct, 2)} % veriyor "
        f"(M1 raporundaki değerle aynı olmalı).")
    sig = vp.p_holm < 0.05
    direction = "artıyor" if vp.effect_pct > 0 else "azalıyor"
    add(f"- Maç sonrası saatlerde araç sayısı kontrol günlerine göre **{tr(vp.effect_pct)} %** "
        f"[%95 GA {tr(vp.effect_pct_low)}; {tr(vp.effect_pct_high)}], Holm p {pfmt(vp.p_holm)}: "
        + (f"araç sayısı anlamlı biçimde {direction}." if sig else "sıfırdan ayırt edilemiyor."))
    if sig and vp.effect_pct > 0:
        add("- Yorum: hız düşerken araç sayısı artıyor. Bu, yavaşlamanın büyük ölçüde **talep artışından** (maça "
            "gelen/giden araçlar) kaynaklandığıyla tutarlı.")
    elif sig and vp.effect_pct < 0:
        add("- Yorum: hız düşerken saatte ölçülen araç sayısı da azalıyor. Bu, yolların kapasitesinin aşıldığı "
            "(tıkanık rejim) ya da yol kapamaları/güvenlik önlemleriyle akışın kısıldığı durumla tutarlı.")
    else:
        add("- Yorum: araç sayısında belirgin bir değişim yok; hız düşüşü, ölçülen araç sayısını değiştirmeden "
            "gerçekleşiyor (ör. aynı araçların daha yavaş ilerlemesi).")
    add("- Araç sayısı gerçek trafik hacmi değil, göreli bir göstergedir. Sonuç keşifseldir.\n")

    add("## 2. Pencere sonuçları (M1 yapısı)\n")
    add("| Pencere | Hız etkisi % [%95 GA] | Hız Holm p (tek yönlü) | Araç sayısı etkisi % [%95 GA] | Araç Holm p (iki yönlü) |")
    add("|---|---|---|---|---|")
    for w in mh.WINDOWS:
        a, b = s.loc[w], v.loc[w]
        add(f"| {lab[w]} | {tr(a.effect_pct, 2)} [{tr(a.effect_pct_low, 2)}; {tr(a.effect_pct_high, 2)}] | "
            f"{pfmt(a.p_holm)} | {tr(b.effect_pct, 2)} [{tr(b.effect_pct_low, 2)}; {tr(b.effect_pct_high, 2)}] | "
            f"{pfmt(b.p_holm)} |")
    add("\n![Hız ve araç sayısı](figures/model_vehicles.png)\n")

    add("## 3. Saat saat (olay çalışması)\n")
    add("| rel_hour | " + " | ".join(str(k) for k in range(-6, 7)) + " |")
    add("|---|" + "---|" * 13)
    for label in OUTCOMES.values():
        g = es[es.outcome == label].set_index("rel_hour")
        add(f"| {label} (%) | " + " | ".join(tr(g.loc[k].effect_pct) for k in range(-6, 7)) + " |")
    add("")

    add("## 4. Stadyumlara göre (maç sonrası, +2..+3)\n")
    add("| Stadyum | Hız % [%95 GA] | Araç sayısı % [%95 GA] |")
    add("|---|---|---|")
    post = st[st.window == "post"]
    for sid in mh.STADIUMS:
        a = post[(post.outcome == "Hız") & (post.stadium_id == sid)].iloc[0]
        b = post[(post.outcome == "Araç sayısı") & (post.stadium_id == sid)].iloc[0]
        add(f"| {ST_NAME[sid]} | {tr(a.effect_pct)} [{tr(a.effect_pct_low)}; {tr(a.effect_pct_high)}] | "
            f"{tr(b.effect_pct)} [{tr(b.effect_pct_low)}; {tr(b.effect_pct_high)}] |")
    add("")

    add("## 5. Sınırlılıklar\n")
    add("- NUMBER_OF_VEHICLES, İBB'nin o hücrede o saatte ölçtüğü farklı araç sayısı; ölçüm kaynağının kapsamı "
        "(ör. bağlantılı araç oranı) zamanla değişebilir. Sabit etkiler aynı maçın yakın haftalarını karşılaştırdığı "
        "için yavaş değişen kapsam farkları büyük ölçüde dengelenir.")
    add("- Hız ve araç sayısı aynı ölçümden geldiği için birbirinden bağımsız iki kanıt değil.")
    add("- Yorum (talep artışı / tıkanık rejim) gözlemsel ve keşifseldir.\n")
    add("## 6. Yeniden üretim\n")
    add("```powershell\n.\\.venv\\Scripts\\python.exe src/model_vehicles.py\n```\n")
    add(f"Sürümler: {json.dumps(manifest['versions'], ensure_ascii=False)}.")
    (REPORTS / "ARAC_SAYISI_RAPORU.md").write_text("\n".join(L), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-report", action="store_true")
    ap.parse_args()
    inp = load_with_vehicles()
    m = inp["matches"]
    ids, _ = mh.main_sample(inp)
    controls, n_dropped = mh.drop_event_controls(inp["controls"], m, mh.stadium_event_dates(inp["events"]))
    main_m = m[m.match_id.isin(ids)]
    x = add_vehicle_outcome(mh.prepare(main_m, controls, inp))
    print(f"Model tablosu: {len(x):,} satır, {x.match_id.nunique()} maç (M1 ile aynı olmalı: 80,286 satır, 276 maç)")
    win = window_models(x)
    print(win[["outcome", "window", "effect_pct", "effect_pct_low", "effect_pct_high", "p_holm"]]
          .round(4).to_string(index=False))
    es = event_study(main_m, controls, inp)
    st = stadium_models(x.copy())
    PROCESSED.mkdir(parents=True, exist_ok=True)
    win.to_csv(PROCESSED / "model_vehicles_windows.csv", index=False)
    es.to_csv(PROCESSED / "model_vehicles_event_study.csv", index=False)
    st.to_csv(PROCESSED / "model_vehicles_stadium.csv", index=False)
    import statsmodels
    manifest = dict(n_matches=int(x.match_id.nunique()), n_rows=int(len(x)), event_controls_dropped=n_dropped,
                    versions={"python": sys.version.split()[0], "pandas": pd.__version__,
                              "statsmodels": statsmodels.__version__})
    (PROCESSED / "model_vehicles_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if "--no-report" in sys.argv:
        return
    make_figure(es, st)
    write_report(win, es, st, manifest)
    print("\nBitti. Rapor: reports/ARAC_SAYISI_RAPORU.md")


if __name__ == "__main__":
    main()
