r"""
compare_runs.py - Beşiktaş koordinat düzeltmesi öncesi ve sonrası ana sonuçları yan yana koyar.

Çalıştırma (proje kökünden):
    python src/compare_runs.py --old "$HOME\Documents\yedek_bjk_oncesi\processed"   (PowerShell)

  --old  düzeltmeden ÖNCE alınmış data/processed yedeğinin klasörü
  --new  düzeltmeden SONRAKİ klasör (varsayılan: data/processed)

Çıktılar: reports/DUZELTME_KARSILASTIRMA.md ve data/processed/duzeltme_karsilastirma.csv

Ne bekliyoruz?
  Beşiktaş'ın hücreleri değiştiği için en büyük fark Beşiktaş satırlarında olmalı. Diğer stadyumlar da biraz
  değişebilir: Kasımpaşa ile ortak hücreler, ortak kontrol günü kuralları ve havuzlanmış modeller yüzünden.
  Bir dosya iki klasörden birinde yoksa (ör. eski çalıştırmada ml_tune hiç bitmediyse) o tablo atlanır.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import PROCESSED, ROOT  # noqa: E402

WIN = {"pre": "maç öncesi", "during": "maç sırası", "post": "maç sonrası"}
WIN_ORDER = ["pre", "during", "post"]


def read(folder: Path, name: str) -> pd.DataFrame | None:
    f = folder / name
    return pd.read_csv(f) if f.exists() else None


def fmt(x, nd=2) -> str:
    if x is None or pd.isna(x):
        return "–"
    return f"{x:.{nd}f}".replace(".", ",")


def pfmt(p) -> str:
    if p is None or pd.isna(p):
        return "–"
    return "<0,0001" if p < 1e-4 else fmt(p, 4)


def side_by_side(old: pd.DataFrame, new: pd.DataFrame, keys: list[str], value: str) -> pd.DataFrame:
    o = old[keys + [value]].rename(columns={value: "old"})
    n = new[keys + [value]].rename(columns={value: "new"})
    m = o.merge(n, on=keys, how="outer")
    m["diff"] = m.new - m.old
    return m


# ---------------------------------------------------------------------------
# Tablolar: her fonksiyon (başlık, tablo, uzun biçimli satırlar) döndürür
# ---------------------------------------------------------------------------
def t_panel(o, n):
    keys = ["stadium_id"]
    rows = []
    for c in ["0", "1", "2", "total"]:
        m = side_by_side(o, n, keys, c)
        m["metric"] = f"panel_cells_ring{c}" if c != "total" else "panel_cells_total"
        rows.append(m)
    long = pd.concat(rows)
    tab = ["| Stadyum | Halka 0 | Halka 1 | Halka 2 | Toplam |", "|---|---|---|---|---|"]
    for s in o.stadium_id:
        r = long[long.stadium_id == s].set_index("metric")
        cells = [f"{int(r.loc[k, 'old'])} → {int(r.loc[k, 'new'])}" for k in
                 ["panel_cells_ring0", "panel_cells_ring1", "panel_cells_ring2", "panel_cells_total"]]
        tab.append(f"| {s} | " + " | ".join(cells) + " |")
    return "Sabit paneldeki hücre sayısı (önce → sonra)", "\n".join(tab), long.assign(table="panel")


def t_funnel(o, n):
    m = side_by_side(o, n, ["stadium_id"], "h1_sample")
    tab = ["| Stadyum | H1 örneklemi (önce) | H1 örneklemi (sonra) |", "|---|---|---|"]
    for r in m.itertuples():
        tab.append(f"| {r.stadium_id} | {int(r.old)} | {int(r.new)} |")
    return "Analize giren maç sayısı (Faz 1 kuralı)", "\n".join(tab), m.assign(table="funnel", metric="h1_sample")


def t_m1(o, n):
    keys = ["scenario", "window"]
    # km/s ölçeğindeki senaryoda yüzde yok: katsayının kendisi (km/s) gösterilir
    o, n = o.copy(), n.copy()
    for d in (o, n):
        kmh = d.effect_pct.isna()
        d["effect_pct"] = d.effect_pct.fillna(d.coef)
        d["effect_pct_low"] = d.effect_pct_low.fillna(d.ci_low)
        d["effect_pct_high"] = d.effect_pct_high.fillna(d.ci_high)
        d.loc[kmh, "scenario"] = d.loc[kmh, "scenario"] + " (km/s)"
    m = side_by_side(o, n, keys, "effect_pct")
    lo = side_by_side(o, n, keys, "effect_pct_low")
    hi = side_by_side(o, n, keys, "effect_pct_high")
    ph = side_by_side(o, n, keys, "p_holm")
    nm = side_by_side(o, n, keys, "n_matches")
    tab = ["| Senaryo | Pencere | Önce: etki % [%95 GA] | Sonra: etki % [%95 GA] | Fark (puan) | Holm p (sonra) | Maç (önce → sonra) |",
           "|---|---|---|---|---|---|---|"]
    order = list(dict.fromkeys(o.scenario.tolist() + n.scenario.tolist()))
    for sc in order:
        for w in WIN_ORDER:
            sel = (m.scenario == sc) & (m.window == w)
            if not sel.any():
                continue
            r = m[sel].iloc[0]
            rl, rh = lo[sel].iloc[0], hi[sel].iloc[0]
            rp, rn = ph[sel].iloc[0], nm[sel].iloc[0]
            tab.append(f"| {sc} | {WIN[w]} | {fmt(r.old)} [{fmt(rl.old)}; {fmt(rh.old)}] | "
                       f"{fmt(r.new)} [{fmt(rl.new)}; {fmt(rh.new)}] | {fmt(r['diff'])} | {pfmt(rp.new)} | "
                       f"{fmt(rn.old, 0)} → {fmt(rn.new, 0)} |")
    return ("H1 regresyonu: tüm senaryolar (M1_main ana sonuç)", "\n".join(tab),
            m.assign(table="model_h1", metric="effect_pct"))


def t_stadium(o, n):
    m = side_by_side(o, n, ["stadium_id", "window"], "effect_pct")
    tab = ["| Stadyum | " + " | ".join(WIN[w] for w in WIN_ORDER) + " |", "|---|---|---|---|"]
    for s in o.stadium_id.unique():
        cells = []
        for w in WIN_ORDER:
            r = m[(m.stadium_id == s) & (m.window == w)].iloc[0]
            cells.append(f"{fmt(r.old)} → **{fmt(r.new)}**")
        tab.append(f"| {s} | " + " | ".join(cells) + " |")
    return "Stadyum bazında M1 etkisi (%, önce → sonra)", "\n".join(tab), m.assign(table="stadium", metric="effect_pct")


def t_perm(o, n):
    m = side_by_side(o, n, ["window"], "effect_pct_obs")
    p = side_by_side(o, n, ["window"], "p_one_sided")
    tab = ["| Pencere | Etki % (önce → sonra) | Permütasyon p (önce → sonra) |", "|---|---|---|"]
    for w in WIN_ORDER:
        r, rp = m[m.window == w].iloc[0], p[p.window == w].iloc[0]
        tab.append(f"| {WIN[w]} | {fmt(r.old)} → {fmt(r.new)} | {pfmt(rp.old)} → {pfmt(rp.new)} |")
    return "Permütasyon testi", "\n".join(tab), m.assign(table="permutation", metric="effect_pct_obs")


def t_distance(o, n):
    m = side_by_side(o, n, ["dist_band", "window"], "effect_pct")
    c = side_by_side(o, n, ["dist_band", "window"], "n_cells")
    tab = ["| Mesafe | Hücre (önce → sonra) | " + " | ".join(WIN[w] for w in WIN_ORDER) + " |", "|---|---|---|---|---|"]
    for b in o.dist_band.unique():
        rc = c[(c.dist_band == b) & (c.window == "post")].iloc[0]
        cells = [f"{fmt(m[(m.dist_band == b) & (m.window == w)].iloc[0].old)} → "
                 f"{fmt(m[(m.dist_band == b) & (m.window == w)].iloc[0].new)}" for w in WIN_ORDER]
        tab.append(f"| {b} | {fmt(rc.old, 0)} → {fmt(rc.new, 0)} | " + " | ".join(cells) + " |")
    return "Mesafe bantları (%, önce → sonra)", "\n".join(tab), m.assign(table="distance", metric="effect_pct")


def t_attendance(o, n):
    o, n = o[o.model == "E4a_within_stadium"], n[n.model == "E4a_within_stadium"]
    m = side_by_side(o, n, ["window"], "pct_points_per_10k")
    tab = ["| Pencere | 10 bin seyirci başına etki, puan (önce → sonra) |", "|---|---|"]
    for w in WIN_ORDER:
        r = m[m.window == w].iloc[0]
        tab.append(f"| {WIN[w]} | {fmt(r.old)} → {fmt(r.new)} |")
    return "Seyirci doz-etki (stadyum içi)", "\n".join(tab), m.assign(table="attendance", metric="pct_points_per_10k")


def t_ml(o, n):
    keep = lambda d: d[d.fold == "İki kat birlikte"]  # noqa: E731
    m = side_by_side(keep(o), keep(n), ["subset", "model"], "MAE")
    tab = ["| Alt küme | Model | MAE önce | MAE sonra |", "|---|---|---|---|"]
    for r in m.itertuples():
        tab.append(f"| {r.subset} | {r.model} | {fmt(r.old, 3)} | {fmt(r.new, 3)} |")
    return "LightGBM tahmin hatası (km/s, iki test yılı birlikte)", "\n".join(tab), m.assign(table="ml", metric="MAE")


def t_ml_gain(o, n):
    m = side_by_side(o, n, ["group"], "gain_pct")
    s = side_by_side(o, n, ["group"], "share_improved")
    tab = ["| Grup | Maç bilgisinin kazancı % (önce → sonra) | İyileşen maç payı (önce → sonra) |", "|---|---|---|"]
    for r, rs in zip(m.itertuples(), s.itertuples()):
        tab.append(f"| {r.group} | {fmt(r.old, 1)} → {fmt(r.new, 1)} | {fmt(rs.old, 2)} → {fmt(rs.new, 2)} |")
    return "LightGBM: maç bilgisinin maç başına kazancı", "\n".join(tab), m.assign(table="ml_gain", metric="gain_pct")


def t_compare(o, n):
    m = side_by_side(o, n, ["learner"], "gain_pct")
    tab = ["| Yöntem | Maç bilgisinin kazancı % (önce → sonra) |", "|---|---|"]
    for r in m.itertuples():
        tab.append(f"| {r.learner} | {fmt(r.old, 1)} → {fmt(r.new, 1)} |")
    return "Üç yöntemde maç bilgisinin kazancı", "\n".join(tab), m.assign(table="ml_compare", metric="gain_pct")


TABLES = [
    ("descriptive_panel_cells.csv", t_panel),
    ("descriptive_match_funnel.csv", t_funnel),
    ("model_h1_results.csv", t_m1),
    ("model_h1_stadium.csv", t_stadium),
    ("ext_permutation.csv", t_perm),
    ("ext_distance_bands.csv", t_distance),
    ("ext_attendance_slopes.csv", t_attendance),
    ("ml_metrics.csv", t_ml),
    ("ml_per_match_summary.csv", t_ml_gain),
    ("ml_compare_gain_by_learner.csv", t_compare),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--old", required=True, type=Path, help="düzeltme öncesi data/processed yedeği")
    ap.add_argument("--new", type=Path, default=PROCESSED, help="düzeltme sonrası klasör")
    ap.add_argument("--out", type=Path, default=ROOT / "reports" / "DUZELTME_KARSILASTIRMA.md")
    args = ap.parse_args()
    if not args.old.exists():
        sys.exit(f"{args.old} bulunamadı.")
    if args.old.resolve() == args.new.resolve():
        sys.exit("--old ve --new aynı klasör; önce/sonra karşılaştırması için yedek klasörünü verin.")

    lines = ["# Beşiktaş koordinat düzeltmesi: önce / sonra", "",
             "Düzeltme (27.11.2026): Beşiktaş stadyumu (41,0391; 29,0073) yerine (41,03917; 28,99417) alındı. "
             "Eski nokta stadyumun ~1,1 km doğusundaydı ve içinde yol olmayan bir hücreye (sxk9kn) düşüyordu; "
             "Beşiktaş'ın halka 0'ı boştu ve halka 0-1 alanı bir hücre sütunu (~1 km) doğuya kaymıştı: doğudaki 3 hücre "
             "içerde, batıdaki 3 hücre (Taksim/Maçka tarafı) dışarıdaydı. Ayrıntı: `src/collect_ibb.py`.", "",
             f"Önce: `{args.old}`  ", f"Sonra: `{args.new}`", ""]
    longs, skipped = [], []
    for name, fn in TABLES:
        o, n = read(args.old, name), read(args.new, name)
        if o is None or n is None:
            skipped.append(f"{name} ({'önce' if o is None else 'sonra'} yok)")
            continue
        title, md, long = fn(o, n)
        lines += [f"## {title}", "", md, ""]
        longs.append(long.assign(file=name))
    if skipped:
        lines += ["## Atlanan tablolar", "", *[f"- {s}" for s in skipped], ""]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines), encoding="utf-8")
    if longs:
        pd.concat(longs, ignore_index=True).to_csv(args.new / "duzeltme_karsilastirma.csv", index=False)
    print("\n".join(lines))
    print(f"\nYazıldı: {args.out}")


if __name__ == "__main__":
    main()
