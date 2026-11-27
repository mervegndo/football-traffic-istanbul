"""
model_extensions.py - H1 modelinin üç eki (final aşaması, keşifsel).

Çalıştırma (proje kökünden, .venv aktifken):
    python src/model_extensions.py              # üç ek + rapor + şekiller
    python src/model_extensions.py --perms 200  # permütasyon sayısını azaltarak hızlı deneme

Bu dosya model_h1.py'deki ana modeli (M1) DEĞİŞTİRMEZ, aynı veriyi ve aynı fonksiyonları kullanır.
Sade anlatım: docs/KOD_ACIKLAMA_model_extensions.md

E1  Maç sonucu ve derbi
    Ev sahibi kazandı / berabere / kaybetti. Soru: maç sonrası trafik sonuca göre değişiyor mu?
    Doğal bir yanlışlama testi içerir: sonuç maç bitmeden bilinmez, o yüzden MAÇ ÖNCESİ penceresinde
    sonuç etkisi SIFIR olmalı. Orada da fark çıkarsa, farkı sonuç değil maç türü yaratıyor demektir.

E2  Mesafeye göre etki (uzamsal azalma)
    Halka 0, 1 ve 2'deki her hücrenin stadyuma uzaklığı (km, hücre merkezinden) hesaplanır.
      (a) Her stadyumun kendi etkisi + ortak bir "km başına değişim" eğimi.
      (b) Aynı model, hücrenin otoyol olup olmadığı da kontrol edilerek (H6 tanımı: gece 02-05
          medyan hızı > 60 km/s). Böylece "uzak hücreler otoyol olduğu için mi etkisiz" sorusu ayrılır.
      (c) Mesafe bantları (<1 km, 1-2 km, 2+ km): eğimin doğrusal olduğu varsayımına gerek kalmaz.
      (d) Her hücrenin kendi etkisi: harita için.

E4  Seyirci sayısı (doz-etki): seyirci arttıkça yavaşlama artıyor mu? Ayrıntı e4_attendance().

E3  Permütasyon testi (randomization inference)
    Her maçın "maç günü" etiketi, o maçın kendi günleri (maç günü + kontrol günleri) arasında rastgele
    yer değiştirilir ve M1 yeniden tahmin edilir. Bu 2000 kez tekrarlanır. Gerçek etki bu "şans
    dağılımının" neresinde? p = (1 + gerçek kadar uç çıkan permütasyon sayısı) / (1 + permütasyon sayısı).
    Standart hataya ve normal dağılım varsayımına dayanmaz.

Çıktılar: data/processed/ext_*.csv, reports/figures/ext_*.png, reports/EXTENSIONS_RAPORU.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import INTERIM, PROCESSED, ROOT  # noqa: E402
from geo_utils import decode  # noqa: E402
import model_h1 as mh  # noqa: E402

WINDOWS = mh.WINDOWS
STADIUMS = mh.STADIUMS
FIGURES = ROOT / "reports" / "figures"

# Stadyum koordinatları (collect_ibb.py ile aynı olmalı; tests/test_stadiums.py kontrol eder)
STADIUM_XY = {
    "FB": (40.98778, 29.03694),
    "BJK": (41.03917, 28.99417),   # 27.11.2026 düzeltildi (bkz. collect_ibb.py)
    "GS": (41.10278, 28.99056),
    "IBFK": (41.12278, 28.80861),
    "KAS": (41.03278, 28.97250),
}
DIST_BANDS = [(0.0, 1.0, "<1 km"), (1.0, 2.0, "1-2 km"), (2.0, 99.0, "2+ km")]
HIGHWAY_NIGHT_KMH = 60     # PROJE_REHBERI H6 tanımı


# ---------------------------------------------------------------------------
# Ortak hazırlık
# ---------------------------------------------------------------------------
def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi, dlmb = p2 - p1, np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


def cell_table(inp: dict) -> pd.DataFrame:
    """Panel hücreleri: stadyum, geohash, halka, merkez koordinatı, stadyuma uzaklık, gece medyan hızı."""
    cells = inp["cells"]
    c = cells[["stadium_id", "geohash", "ring"]].drop_duplicates().reset_index(drop=True)
    c[["lat", "lon"]] = pd.DataFrame([decode(g) for g in c.geohash], index=c.index)
    c["dist_km"] = [haversine_km(*STADIUM_XY[s], la, lo) for s, la, lo in zip(c.stadium_id, c.lat, c.lon)]
    night = cells[cells.datetime_local.dt.hour.between(2, 5)]
    nm = night.groupby(["stadium_id", "geohash"]).avg_speed.median().rename("night_median_kmh")
    c = c.merge(nm, on=["stadium_id", "geohash"], how="left")
    c["highway"] = (c.night_median_kmh > HIGHWAY_NIGHT_KMH).astype(int)
    c["dist_band"] = pd.cut(c.dist_km, [b[0] for b in DIST_BANDS] + [DIST_BANDS[-1][1]],
                            labels=[b[2] for b in DIST_BANDS], right=False).astype(str)
    return c


def add_results(x: pd.DataFrame, all_matches: pd.DataFrame) -> pd.DataFrame:
    m = all_matches[["match_id", "home_goals", "away_goals"]].copy()
    m["home_win"] = (m.home_goals > m.away_goals).astype(int)
    m["home_loss"] = (m.home_goals < m.away_goals).astype(int)
    m["draw"] = (m.home_goals == m.away_goals).astype(int)
    m["total_goals"] = m.home_goals + m.away_goals
    return x.merge(m, on="match_id", how="left")


def main_inputs():
    inp = mh.load_inputs()
    m = inp["matches"]
    ids, _ = mh.main_sample(inp)
    ev_dates = mh.stadium_event_dates(inp["events"])
    controls, _ = mh.drop_event_controls(inp["controls"], m, ev_dates)
    return inp, m[m.match_id.isin(ids)], controls


def interaction_model(x: pd.DataFrame, mods: list[str]) -> pd.DataFrame:
    """MAÇ_w + MAÇ_w x moderatör (+ kontrol değişkenleri). model_h1.heterogeneity ile aynı mantık."""
    base = mh.window_dummies(x)
    inter = []
    for w in WINDOWS:
        for mod in mods:
            c = f"MAC_{w}:{mod}"
            x[c] = x[f"MAC_{w}"] * x[mod]
            inter.append(c)
    res = mh.fit_fe(x, base + inter + list(mh.COVARIATES), weights=mh.match_weights(x, "window"))
    t = mh.coef_table(res, base + inter, log_scale=True)
    t["window"] = t.term.str.extract(r"MAC_(\w+?)(?::|$)")[0]
    t["moderator"] = t.term.str.extract(r":(.+)$")[0].fillna("(referans)")
    t["diff_pct_points"] = np.where(t.moderator != "(referans)", 100 * t.coef, np.nan)
    return t


# ---------------------------------------------------------------------------
# E1: maç sonucu ve derbi
# ---------------------------------------------------------------------------
def e1_results(x: pd.DataFrame, all_matches: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    x = add_results(x.copy(), all_matches)
    for s in STADIUMS[1:]:
        x[f"st_{s}"] = (x.stadium_id == s).astype(int)
    stad = [f"st_{s}" for s in STADIUMS[1:]]

    # Ana: sonuç + derbi + seyircisiz + hafta sonu + stadyum (referans: beraberlik, derbi değil, seyircili, hafta içi, FB)
    mods = ["home_win", "home_loss", "is_derby", "no_fans", "weekend"] + stad
    t = interaction_model(x.copy(), mods)
    t.insert(0, "model", "E1_all")
    # Sadece seyircili maçlar (sonuç kutlaması seyirci gerektirir)
    xf = x[x.no_fans == 0].copy()
    tf = interaction_model(xf, ["home_win", "home_loss", "is_derby", "weekend"] + stad)
    tf.insert(0, "model", "E1_fans_only")
    out = pd.concat([t, tf], ignore_index=True)
    key = out.moderator.isin(["home_win", "home_loss", "is_derby"])
    out["q_bh_fdr"] = np.nan
    for mname in out.model.unique():
        sel = key & (out.model == mname)
        out.loc[sel, "q_bh_fdr"] = multipletests(out.loc[sel, "p_two_sided"], method="fdr_bh")[1]

    # Grup sayıları (raporda n göstermek için)
    mm = x.drop_duplicates("match_id")
    counts = {"n_matches": int(len(mm)), "home_win": int(mm.home_win.sum()), "draw": int(mm.draw.sum()),
              "home_loss": int(mm.home_loss.sum()), "derby": int(mm.is_derby.sum()),
              "fans_matches": int((mm.no_fans == 0).sum())}

    # Basit betimleme: sonuç grubuna göre ayrı pencere etkileri (yalnızca seyircili maçlar)
    rows = []
    for grp in ["home_win", "draw", "home_loss"]:
        xx = xf[xf[grp] == 1].copy()
        res, terms = mh.run_window_model(xx)
        tt = mh.coef_table(res, terms, log_scale=True)
        tt["group"] = grp
        tt["n_matches"] = xx.match_id.nunique()
        rows.append(tt)
    by_group = pd.concat(rows, ignore_index=True)
    by_group["window"] = by_group.term.str.replace("MAC_", "", regex=False)
    return out, by_group, counts


# ---------------------------------------------------------------------------
# E2: mesafe
# ---------------------------------------------------------------------------
def e2_distance(main_m, controls, inp, cells: pd.DataFrame) -> dict[str, pd.DataFrame]:
    x = mh.prepare(main_m, controls, inp, rings=(0, 1, 2))
    x = x.merge(cells[["stadium_id", "geohash", "dist_km", "highway", "dist_band"]],
                on=["stadium_id", "geohash"], how="left")
    mh.window_dummies(x)
    wts = mh.match_weights(x, "window")

    # (a) ve (b): her stadyumun kendi düzeyi + ortak km eğimi (+ otoyol)
    st_terms = []
    for s in STADIUMS:
        for w in WINDOWS:
            c = f"MAC_{w}@{s}"
            x[c] = x[f"MAC_{w}"] * (x.stadium_id == s)
            st_terms.append(c)
    slope, hw = [], []
    for w in WINDOWS:
        x[f"MAC_{w}:dist_km"] = x[f"MAC_{w}"] * x.dist_km
        x[f"MAC_{w}:highway"] = x[f"MAC_{w}"] * x.highway
        slope.append(f"MAC_{w}:dist_km")
        hw.append(f"MAC_{w}:highway")
    out = []
    for name, regs in [("E2a_slope", slope), ("E2b_slope_highway", slope + hw)]:
        res = mh.fit_fe(x, st_terms + regs + list(mh.COVARIATES), weights=wts)
        t = mh.coef_table(res, regs, log_scale=False)
        t["model"] = name
        t["pct_points_per_km"] = 100 * t.coef
        out.append(t)
    slopes = pd.concat(out, ignore_index=True)
    slopes["window"] = slopes.term.str.extract(r"MAC_(\w+?):")[0]
    slopes["moderator"] = slopes.term.str.extract(r":(.+)$")[0]

    # (c) bantlar (otoyol hücreleri hariç: uzaklık ile yol tipi karışmasın)
    xb = x[x.highway == 0].copy()
    band_terms = []
    for _, _, lab in DIST_BANDS:
        for w in WINDOWS:
            c = f"MAC_{w}@{lab}"
            xb[c] = xb[f"MAC_{w}"] * (xb.dist_band == lab)
            band_terms.append(c)
    res = mh.fit_fe(xb, band_terms + list(mh.COVARIATES), weights=mh.match_weights(xb, "window"))
    bands = mh.coef_table(res, band_terms, log_scale=True)
    bands["window"] = bands.term.str.extract(r"MAC_(\w+)@")[0]
    bands["dist_band"] = bands.term.str.split("@").str[1]
    n_cells = xb.drop_duplicates(["stadium_id", "geohash"]).groupby("dist_band").size()
    bands["n_cells"] = bands.dist_band.map(n_cells)

    # (d) her hücre ayrı (harita için). Ortak hücreler iki stadyumda ayrı satır.
    cell_terms = []
    x["cell_key"] = x.stadium_id + "|" + x.geohash
    new_cols = {}
    for k in sorted(x.cell_key.unique()):
        for w in WINDOWS:
            c = f"MAC_{w}@{k}"
            new_cols[c] = x[f"MAC_{w}"] * (x.cell_key == k)
            cell_terms.append(c)
    x = pd.concat([x, pd.DataFrame(new_cols, index=x.index)], axis=1)
    res = mh.fit_fe(x, cell_terms + list(mh.COVARIATES), weights=wts)
    per_cell = mh.coef_table(res, cell_terms, log_scale=True)
    per_cell["window"] = per_cell.term.str.extract(r"MAC_(\w+)@")[0]
    per_cell[["stadium_id", "geohash"]] = per_cell.term.str.split("@").str[1].str.split("|", expand=True)
    n_m = x[x.is_match == 1].groupby(["stadium_id", "geohash"]).match_id.nunique().rename("n_matches")
    per_cell = per_cell.merge(n_m, on=["stadium_id", "geohash"], how="left")
    per_cell = per_cell.merge(cells, on=["stadium_id", "geohash"], how="left")
    return {"slopes": slopes, "bands": bands, "per_cell": per_cell}


# ---------------------------------------------------------------------------
# E4: seyirci sayısı (doz-etki)
# ---------------------------------------------------------------------------
ATT_BANDS = [(0, 10_000, "<10 bin"), (10_000, 30_000, "10-30 bin"), (30_000, 10**7, "30 bin+")]


def e4_attendance(x: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Seyirci arttıkça yavaşlama artıyor mu? Yalnızca seyircili ve seyirci sayısı bilinen maçlar.

    (a) MAÇ_w x (seyirci / 10.000) + MAÇ_w x stadyum: eğim STADYUMUN İÇİNDEKİ farklardan gelir
        (ör. FB'nin 25 bin ve 45 bin seyircili maçları). Stadyumlar arası farklar (büyük stadyum = büyük
        etki) bu eğime karışmaz. Asıl test bu.
    (b) Aynı model stadyum terimleri olmadan: stadyumlar arası farkları da kullanır (betimleyici).
    (c) Seyirci bantları (<10 bin, 10-30 bin, 30 bin+): eğim doğrusal mı diye bakmak için."""
    f = INTERIM / "attendance.csv"
    if not f.exists():
        print("  ! attendance.csv yok: önce python src/collect_attendance.py")
        return pd.DataFrame(), pd.DataFrame(), {}
    att = pd.read_csv(f, dtype={"match_id": str})[["match_id", "attendance", "attendance_source"]]
    x = x.merge(att, on="match_id", how="left")
    x = x[(x.attendance_source == "wikipedia") & (x.no_fans == 0)].copy()
    x["att_10k"] = x.attendance / 10_000
    for s in STADIUMS[1:]:
        x[f"st_{s}"] = (x.stadium_id == s).astype(int)
    stad = [f"st_{s}" for s in STADIUMS[1:]]
    out = []
    for name, mods in [("E4a_within_stadium", ["att_10k"] + stad), ("E4b_pooled", ["att_10k"])]:
        t = interaction_model(x.copy(), mods)
        t = t[t.moderator == "att_10k"].copy()
        t["model"] = name
        t["pct_points_per_10k"] = 100 * t.coef
        out.append(t)
    slopes = pd.concat(out, ignore_index=True)

    xb = x.copy()
    mh.window_dummies(xb)
    terms = []
    for lo, hi, lab in ATT_BANDS:
        for w in WINDOWS:
            c = f"MAC_{w}@{lab}"
            xb[c] = xb[f"MAC_{w}"] * ((xb.attendance >= lo) & (xb.attendance < hi))
            terms.append(c)
    res = mh.fit_fe(xb, terms + list(mh.COVARIATES), weights=mh.match_weights(xb, "window"))
    bands = mh.coef_table(res, terms, log_scale=True)
    bands["window"] = bands.term.str.extract(r"MAC_(\w+)@")[0]
    bands["att_band"] = bands.term.str.split("@").str[1]
    mm = x.drop_duplicates("match_id")
    band_n = {lab: int(((mm.attendance >= lo) & (mm.attendance < hi)).sum()) for lo, hi, lab in ATT_BANDS}
    bands["n_matches"] = bands.att_band.map(band_n)
    info = {"n_matches": int(mm.match_id.nunique()),
            "by_stadium": mm.groupby("stadium_id").attendance.agg(["size", "min", "median", "max"]).astype(int)
                            .reset_index().to_dict("records")}
    return slopes, bands, info


# ---------------------------------------------------------------------------
# E3: permütasyon testi
# ---------------------------------------------------------------------------
def _group_demean(a: np.ndarray, g: np.ndarray, n_groups: int) -> np.ndarray:
    """Her sütundan grubunun ortalamasını çıkarır (bincount ile hızlı)."""
    cnt = np.bincount(g, minlength=n_groups).astype(float)
    if a.ndim == 1:
        return a - (np.bincount(g, weights=a, minlength=n_groups) / cnt)[g]
    out = np.empty_like(a, dtype=float)
    for j in range(a.shape[1]):
        out[:, j] = a[:, j] - (np.bincount(g, weights=a[:, j], minlength=n_groups) / cnt)[g]
    return out


def e3_permutation(x: pd.DataFrame, n_perm: int = 2000, seed: int = 20261124) -> tuple[pd.DataFrame, pd.DataFrame]:
    """M1'in permütasyon (rastgele etiket) testi.

    Her maç için günler: maç günü + kontrol günleri. Bir permütasyonda her maçtan rastgele BİR gün
    'sahte maç günü' seçilir (gerçek maç günü de seçilebilir). Sabit etkiler, ağırlıklar ve kontrol
    değişkenleri aynı kalır, sadece etiket değişir. Ağırlık sadece maç x pencere x grup sayısına
    bağlı olduğu için etiketten bağımsızdır."""
    x = x.copy()
    g = pd.factorize(pd.MultiIndex.from_frame(x[mh.KEY]))[0]
    ng = int(g.max() + 1)
    w = np.asarray(mh.match_weights(x, "window"), float)
    sw = np.sqrt(w)
    covs = [c for c in mh.COVARIATES if c in x]
    Z = _group_demean(x[covs].to_numpy(float), g, ng)
    keepz = np.abs(Z).max(axis=0) > 1e-12
    Z = Z[:, keepz]
    y = _group_demean(x["y"].to_numpy(float), g, ng)
    win = x.window.to_numpy()
    win_idx = np.select([win == "pre", win == "during", win == "post"], [0, 1, 2], -1)

    # Her maçın gün listesi
    day_code, days = pd.factorize(x.date)
    match_code, _ = pd.factorize(x.match_id)
    pairs = pd.DataFrame({"m": match_code, "d": day_code}).drop_duplicates()
    by_match = pairs.groupby("m").d.apply(np.array).to_dict()
    true_day = pd.Series(day_code[x.is_match.to_numpy() == 1], index=match_code[x.is_match.to_numpy() == 1])
    true_day = true_day[~true_day.index.duplicated()].to_dict()

    def estimate(chosen: dict[int, int]) -> np.ndarray:
        pick = np.fromiter((chosen[m] for m in match_code), int, len(match_code))
        treated = (day_code == pick)
        D = np.zeros((len(x), 3))
        for k in range(3):
            D[:, k] = treated & (win_idx == k)
        D = _group_demean(D, g, ng)
        X = np.column_stack([D, Z]) * sw[:, None]
        beta, *_ = np.linalg.lstsq(X, y * sw, rcond=None)
        return beta[:3]

    obs = estimate(true_day)
    rng = np.random.default_rng(seed)
    perms = np.empty((n_perm, 3))
    n_days = []
    for i in range(n_perm):
        chosen = {m: rng.choice(ds) for m, ds in by_match.items()}
        perms[i] = estimate(chosen)
    n_days = pd.Series({m: len(ds) for m, ds in by_match.items()})

    rows = []
    for k, wname in enumerate(WINDOWS):
        p_one = (1 + np.sum(perms[:, k] <= obs[k])) / (1 + n_perm)
        p_two = (1 + np.sum(np.abs(perms[:, k]) >= abs(obs[k]))) / (1 + n_perm)
        rows.append(dict(window=wname, coef_obs=obs[k], effect_pct_obs=100 * np.expm1(obs[k]),
                         perm_mean_pct=100 * np.expm1(perms[:, k].mean()),
                         perm_p2_5_pct=100 * np.expm1(np.quantile(perms[:, k], 0.025)),
                         perm_p97_5_pct=100 * np.expm1(np.quantile(perms[:, k], 0.975)),
                         p_one_sided=p_one, p_two_sided=p_two, n_perm=n_perm,
                         n_matches=len(by_match), median_days_per_match=float(n_days.median())))
    t = pd.DataFrame(rows)
    t["p_holm"] = multipletests(t.p_one_sided, method="holm")[1]
    draws = pd.DataFrame(100 * np.expm1(perms), columns=[f"{w}_pct" for w in WINDOWS])
    return t, draws


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--perms", type=int, default=2000, help="permütasyon sayısı (varsayılan 2000)")
    ap.add_argument("--no-report", action="store_true")
    args = ap.parse_args()

    inp, main_m, controls = main_inputs()
    x = mh.prepare(main_m, controls, inp)
    print(f"Ana örneklem: {x.match_id.nunique()} maç, {len(x):,} satır")

    print("\nE1: maç sonucu ve derbi...")
    e1, e1_groups, e1_counts = e1_results(x, inp["all_matches"])
    print(e1[e1.moderator.isin(["home_win", "home_loss", "is_derby"])]
          [["model", "window", "moderator", "diff_pct_points", "p_two_sided", "q_bh_fdr"]].round(4).to_string(index=False))

    print("\nE2: mesafe...")
    cells = cell_table(inp)
    e2 = e2_distance(main_m, controls, inp, cells)
    print(e2["slopes"][["model", "window", "moderator", "pct_points_per_km", "p_two_sided"]].round(4).to_string(index=False))
    print(e2["bands"][["window", "dist_band", "n_cells", "effect_pct", "effect_pct_low", "effect_pct_high"]]
          .round(2).to_string(index=False))

    print("\nE4: seyirci sayısı...")
    e4, e4_bands, e4_info = e4_attendance(x)
    if len(e4):
        print(e4[["model", "window", "pct_points_per_10k", "p_two_sided"]].round(4).to_string(index=False))
        print(e4_bands[["window", "att_band", "n_matches", "effect_pct", "effect_pct_low", "effect_pct_high"]]
              .round(2).to_string(index=False))

    print(f"\nE3: permütasyon testi ({args.perms} kez)...")
    e3, draws = e3_permutation(x, args.perms)
    print(e3.round(4).to_string(index=False))

    PROCESSED.mkdir(parents=True, exist_ok=True)
    e1.to_csv(PROCESSED / "ext_result_heterogeneity.csv", index=False)
    e1_groups.to_csv(PROCESSED / "ext_result_groups.csv", index=False)
    cells.to_csv(PROCESSED / "ext_cells.csv", index=False)
    e2["slopes"].to_csv(PROCESSED / "ext_distance_slopes.csv", index=False)
    e2["bands"].to_csv(PROCESSED / "ext_distance_bands.csv", index=False)
    e2["per_cell"].to_csv(PROCESSED / "ext_cell_effects.csv", index=False)
    e4.to_csv(PROCESSED / "ext_attendance_slopes.csv", index=False)
    e4_bands.to_csv(PROCESSED / "ext_attendance_bands.csv", index=False)
    e3.to_csv(PROCESSED / "ext_permutation.csv", index=False)
    draws.to_csv(PROCESSED / "ext_permutation_draws.csv", index=False)
    info = {"e1_counts": e1_counts, "e4": e4_info, "n_perm": args.perms, "n_cells": int(len(cells)),
            "n_highway_cells": int(cells.highway.sum())}
    (PROCESSED / "ext_manifest.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.no_report:
        return
    from report_extensions import make_figures, write_report
    make_figures(e1, e1_groups, e2, e3, draws, cells, e4, e4_bands)
    write_report(e1, e1_groups, e1_counts, e2, e3, cells, info, e4, e4_bands)
    print("\nBitti. Rapor: reports/EXTENSIONS_RAPORU.md")


if __name__ == "__main__":
    main()
