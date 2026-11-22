"""
Keşifsel karşılaştırmalar (H2–H6, başlama saati, yağış) ve maç düzeyi regresyon.

Çalıştırma (proje kökünden):  python src/analyze_exploratory.py

Girdi : data/processed/match_effects.csv           (build_dataset.py events)
        data/interim/traffic_cells.parquet, cell_panel.csv, weather_hourly.csv,
        curfews.csv, control_days.csv
Çıktı : data/processed/exploratory_groups.csv      (her grup: n, medyan % ve km/s)
        data/processed/exploratory_tests.csv       (her test: etki, %95 GA, ham p, BH-FDR q)
        data/processed/exploratory_regression.csv  (maç düzeyi OLS katsayıları)
        data/processed/stadium_types.csv           (H6 için hücre sınıflandırması)

Kurallar (PROJE_REHBERI.md bölüm 2, KARARLAR.md):
- Örneklem H1 ile aynı: ring_group == "r01" ve eligible_h1 == 1 (283 maç).
  H4 halkaları karşılaştırdığı için r0, r1, r2 satırlarını kullanır.
- Ölçü diff_pct. Neden: stadyumların hız düzeyi çok farklı (Başakşehir ~90 km/s,
  Kasımpaşa ~28 km/s). 1 km/s'lik düşüş birinde %1, ötekinde %4 demek. Gruplar arası
  karşılaştırmada yüzde fark daha adil. km/s medyanları da tabloya yazılır.
- Grup farkı DOĞRUDAN test edilir ("birinde anlamlı, ötekinde değil" yeterli değil):
  iki grup -> Mann-Whitney U, üç grup -> Kruskal-Wallis, aynı maçın halkaları -> eşleştirilmiş Wilcoxon.
  Hepsi iki yönlü (keşifsel olduğu için yön önceden sabitlenmez).
- Bütün keşifsel testler TEK aile: Benjamini-Hochberg FDR (q). Sonuçlar "keşifsel" diye raporlanır.
- Etki büyüklüğü: medyan farkı (A - B) ve %95 bootstrap GA (grupların içinde maç yeniden örneklenir).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import kruskal, mannwhitneyu, wilcoxon
from statsmodels.stats.multitest import multipletests
import statsmodels.formula.api as smf

from build_dataset import INTERIM, PROCESSED

WINDOWS = ["pre", "during", "post"]
SEED = 20261109
N_BOOT = 5000
HIGHWAY_NIGHT_KMH = 60      # rehber: gece (02-05) medyan hızı > 60 km/s ise "otoyol ağırlıklı" hücre
RAIN_MM = 0.5               # pencerede (7 saat) toplam yağış >= 0.5 mm ise "yağışlı"


# ---------------------------------------------------------------- yardımcılar
def window_hours(kickoff: pd.Timestamp) -> list[pd.Timestamp]:
    """rel_hour -3..+3 saat kutuları (build_dataset.window_hours ile aynı tanım)."""
    base = kickoff.floor("h")
    return [base + pd.Timedelta(hours=k) for k in range(-3, 4)]


def boot_diff_median(a, b, rng, n_boot=N_BOOT):
    """median(a) - median(b) için %95 yüzdelik bootstrap GA. Gruplar ayrı ayrı yeniden örneklenir."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ia = rng.integers(0, len(a), size=(n_boot, len(a)))
    ib = rng.integers(0, len(b), size=(n_boot, len(b)))
    est = np.median(a[ia], axis=1) - np.median(b[ib], axis=1)
    return np.percentile(est, [2.5, 97.5])


def boot_median(x, rng, n_boot=N_BOOT):
    x = np.asarray(x, float)
    idx = rng.integers(0, len(x), size=(n_boot, len(x)))
    return np.percentile(np.median(x[idx], axis=1), [2.5, 97.5])


# ---------------------------------------------------------------- değişkenler
def stadium_types(panel: pd.DataFrame, tc: pd.DataFrame) -> pd.DataFrame:
    """H6: her panel hücresinin gece (02-05) medyan hızı; stadyumun halka 0-1 hücrelerinden
    kaçı otoyol ağırlıklı? Pay 0 ise 'urban', yarıdan fazlaysa 'highway', arada kalırsa 'mixed'."""
    tc = tc.copy()
    tc["datetime_local"] = pd.to_datetime(tc["datetime_local"])
    night = (tc[tc.datetime_local.dt.hour.between(2, 5)]
             .groupby(["stadium_id", "geohash"]).avg_speed.median().rename("night_median_kmh"))
    p = panel[panel.in_panel].merge(night.reset_index(), on=["stadium_id", "geohash"], how="left")
    p["highway_cell"] = p.night_median_kmh > HIGHWAY_NIGHT_KMH
    r01 = p[p.ring <= 1].groupby("stadium_id").agg(
        n_cells_r01=("geohash", "size"), n_highway_r01=("highway_cell", "sum"),
        night_median_r01=("night_median_kmh", "median"))
    r01["highway_share_r01"] = r01.n_highway_r01 / r01.n_cells_r01
    r01["stadium_type"] = np.select(
        [r01.highway_share_r01 == 0, r01.highway_share_r01 > 0.5], ["urban", "highway"], "mixed")
    return r01.reset_index()


def curfew_overlap(kickoffs: pd.Series, curfews: pd.DataFrame) -> pd.Series:
    """Maç penceresinin (-3..+3) herhangi bir saati genel sokağa çıkma kısıtlamasına denk geliyor mu?
    Saat kutusu [h, h+1) ile kısıtlama [başlangıç, bitiş) kesişiyorsa denk gelir."""
    starts = pd.to_datetime(curfews.start_local).to_numpy()
    ends = pd.to_datetime(curfews.end_local).to_numpy()
    out = []
    for k in kickoffs:
        hrs = np.array(window_hours(k), dtype="datetime64[ns]")
        hit = ((hrs[:, None] < ends[None, :]) & (hrs[:, None] + np.timedelta64(1, "h") > starts[None, :])).any()
        out.append(bool(hit))
    return pd.Series(out, index=kickoffs.index)


def window_precip(matches: pd.DataFrame, controls: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    """Maç günü penceresindeki toplam yağış ve kontrol günlerinin aynı saatlerdeki medyan yağışı (mm)."""
    w = weather.set_index(["stadium_id", "datetime_local"]).precipitation
    rows = []
    ctrl = controls.groupby("match_id").control_date.apply(list).to_dict()
    for r in matches.itertuples():
        hrs = window_hours(r.kickoff_local)
        rain_match = sum(w.get((r.stadium_id, h), np.nan) for h in hrs)
        c_vals = []
        for d in ctrl.get(r.match_id, []):
            shift = pd.Timestamp(d) - r.kickoff_local.normalize()
            c_vals.append(sum(w.get((r.stadium_id, h + shift), np.nan) for h in hrs))
        rain_ctrl = float(np.nanmedian(c_vals)) if c_vals else np.nan
        rows.append((r.match_id, rain_match, rain_ctrl))
    out = pd.DataFrame(rows, columns=["match_id", "rain_match_mm", "rain_ctrl_mm"])
    out["rain_excess_mm"] = out.rain_match_mm - out.rain_ctrl_mm
    return out


def match_table() -> pd.DataFrame:
    """Maç başına bir satır: grup değişkenleri. (Pencere/halka satırlarından bağımsız.)"""
    eff = pd.read_csv(PROCESSED / "match_effects.csv", parse_dates=["kickoff_local"])
    base = eff[(eff.eligible_h1 == 1)].drop_duplicates("match_id")[
        ["match_id", "stadium_id", "season", "kickoff_local", "is_derby", "is_weekend", "dow", "fans_allowed"]].copy()
    base["kickoff_hour"] = base.kickoff_local.dt.hour
    base["kickoff_band"] = pd.cut(base.kickoff_hour, [0, 17, 19, 23], labels=["13-17h", "19h", "20-21h"])
    # H3: hafta içi (Pzt-Cum) akşam (>= 19:00) maçı vs hafta sonu maçı. Hafta içi gündüz maçları H3 dışı.
    base["h3_group"] = np.select(
        [(base.dow <= 4) & (base.kickoff_hour >= 19), base.dow >= 5], ["weekday_evening", "weekend"], "other")

    curfews = pd.read_csv(INTERIM / "curfews.csv")
    curfews = curfews[curfews.scope.str.lower().eq("genel")]
    base["curfew_in_window"] = curfew_overlap(base.kickoff_local, curfews)

    weather = pd.read_csv(INTERIM / "weather_hourly.csv", parse_dates=["datetime_local"])
    controls = pd.read_csv(INTERIM / "control_days.csv")
    base = base.merge(window_precip(base, controls, weather), on="match_id", how="left")
    base["wet_window"] = base.rain_match_mm >= RAIN_MM
    return eff, base


# ---------------------------------------------------------------- testler
def two_group(name, hyp, d, col, a, b, window, rng, note=""):
    xa = d.loc[d[col] == a, "diff_pct"].dropna()
    xb = d.loc[d[col] == b, "diff_pct"].dropna()
    ka = d.loc[d[col] == a, "diff_kmh"].dropna()
    kb = d.loc[d[col] == b, "diff_kmh"].dropna()
    p = mannwhitneyu(xa, xb, alternative="two-sided").pvalue if min(len(xa), len(xb)) >= 3 else np.nan
    lo, hi = boot_diff_median(xa, xb, rng)
    return dict(hypothesis=hyp, comparison=name, window=window, test="Mann-Whitney U (two-sided)",
                group_a=str(a), n_a=len(xa), median_pct_a=xa.median(), median_kmh_a=ka.median(),
                group_b=str(b), n_b=len(xb), median_pct_b=xb.median(), median_kmh_b=kb.median(),
                effect="median_pct_a - median_pct_b", effect_value=xa.median() - xb.median(),
                ci_low=lo, ci_high=hi, p_raw=p, note=note)


def paired_rings(eff_ids, eff, ra, rb, window, rng):
    """H4: aynı maçın iki halkası; fark = halka a - halka b (% puan)."""
    s = eff[(eff.match_id.isin(eff_ids)) & (eff.window == window) & (eff.ring_group.isin([ra, rb]))]
    w = s.pivot_table(index="match_id", columns="ring_group", values="diff_pct").dropna()
    wk = s.pivot_table(index="match_id", columns="ring_group", values="diff_kmh").dropna()
    d = w[ra] - w[rb]
    p = wilcoxon(np.round(d, 10), alternative="two-sided", zero_method="wilcox").pvalue
    lo, hi = boot_median(d, rng)
    return dict(hypothesis="H4", comparison=f"{ra} vs {rb} (paired)", window=window,
                test="Wilcoxon signed-rank, paired (two-sided)",
                group_a=ra, n_a=len(w), median_pct_a=w[ra].median(), median_kmh_a=wk[ra].median(),
                group_b=rb, n_b=len(w), median_pct_b=w[rb].median(), median_kmh_b=wk[rb].median(),
                effect=f"median({ra} - {rb}) per match", effect_value=d.median(),
                ci_low=lo, ci_high=hi, p_raw=p,
                note="BJK has no ring-0 cell, so r0 comparisons exclude BJK" if ra == "r0" else "")


def kickoff_test(d, window, rng):
    groups = [g.diff_pct.dropna() for _, g in d.groupby("kickoff_band", observed=True)]
    p = kruskal(*groups).pvalue
    med = d.groupby("kickoff_band", observed=True).agg(n=("diff_pct", "size"), pct=("diff_pct", "median"),
                                                       kmh=("diff_kmh", "median"))
    early, late = d[d.kickoff_band == "13-17h"].diff_pct, d[d.kickoff_band == "20-21h"].diff_pct
    lo, hi = boot_diff_median(late, early, rng)
    note = "; ".join(f"{k}: n={r.n}, {r.pct:.2f}% / {r.kmh:.2f} km/h" for k, r in med.iterrows())
    return dict(hypothesis="E1", comparison="kickoff band (3 groups)", window=window,
                test="Kruskal-Wallis (3 groups)",
                group_a="20-21h", n_a=len(late), median_pct_a=late.median(),
                median_kmh_a=d[d.kickoff_band == "20-21h"].diff_kmh.median(),
                group_b="13-17h", n_b=len(early), median_pct_b=early.median(),
                median_kmh_b=d[d.kickoff_band == "13-17h"].diff_kmh.median(),
                effect="median_pct(20-21h) - median_pct(13-17h)", effect_value=late.median() - early.median(),
                ci_low=lo, ci_high=hi, p_raw=p, note=note)


def run_tests(eff, base):
    rng = np.random.default_rng(SEED)
    ids = set(base.match_id)
    r01 = eff[(eff.ring_group == "r01") & (eff.match_id.isin(ids))].merge(
        base.drop(columns=["stadium_id", "season", "kickoff_local", "is_derby", "is_weekend", "dow", "fans_allowed"]),
        on="match_id")
    rows, groups = [], []
    for w in WINDOWS:
        d = r01[r01.window == w]
        rows.append(two_group("derby vs non-derby", "H2", d, "is_derby", 1, 0, w, rng))
        rows.append(two_group("weekday evening vs weekend", "H3", d[d.h3_group != "other"],
                              "h3_group", "weekday_evening", "weekend", w, rng,
                              note="weekday daytime matches excluded"))
        rows.append(paired_rings(ids, eff, "r0", "r1", w, rng))
        rows.append(paired_rings(ids, eff, "r1", "r2", w, rng))
        dn = d[~d.curfew_in_window]
        rows.append(two_group("no fans (2020-21) vs fans", "H5", dn, "fans_allowed", 0, 1, w, rng,
                              note=f"matches with a curfew hour in the -3..+3 window excluded "
                                   f"({int(d.curfew_in_window.sum())} matches)"))
        rows.append(two_group("highway vs urban stadium", "H6", d[d.stadium_type != "mixed"],
                              "stadium_type", "highway", "urban", w, rng,
                              note="type from night (02-05h) median speed > 60 km/h; 'mixed' stadiums excluded"))
        rows.append(kickoff_test(d, w, rng))
        rows.append(two_group("wet vs dry window", "E2", d, "wet_window", True, False, w, rng,
                              note=f"wet = >= {RAIN_MM} mm in the 7 window hours; rain also slows traffic, "
                                   "so this mixes a rain effect with a match effect"))
        for col in ["is_derby", "h3_group", "fans_allowed", "stadium_type", "kickoff_band", "wet_window", "stadium_id"]:
            g = d.groupby(col, observed=True).agg(n=("diff_pct", "size"), median_pct=("diff_pct", "median"),
                                                  median_kmh=("diff_kmh", "median")).reset_index()
            g.insert(0, "window", w)
            g.insert(0, "variable", col)
            g = g.rename(columns={col: "group"})
            groups.append(g)
    tests = pd.DataFrame(rows)
    tests["q_bh_fdr"] = multipletests(tests.p_raw.fillna(1), method="fdr_bh")[1]
    tests["significant_q05"] = tests.q_bh_fdr < 0.05
    return tests, pd.concat(groups, ignore_index=True), r01


def regression(r01: pd.DataFrame) -> pd.DataFrame:
    """Maç düzeyi OLS: grup değişkenlerinin etkisi birbirinden arındırılmış olarak.
    Stadyum sabit etkisi var (derbiler sadece büyük üç stadyumda, bu karışmayı ayırmak için).
    Standart hatalar maç TARİHİNE göre kümelenir (aynı gün oynanan maçlar bağımsız değil).
    Bu bir ikincil, betimsel modeldir; FDR ailesine dahil değildir."""
    out = []
    for w in WINDOWS:
        d = r01[r01.window == w].dropna(subset=["diff_pct", "rain_excess_mm"]).copy()
        d["weekday_evening"] = (d.h3_group == "weekday_evening").astype(int)
        d["date"] = d.kickoff_local.dt.date
        f = ("diff_pct ~ is_derby + weekday_evening + fans_allowed + C(kickoff_band, Treatment('19h'))"
             " + rain_excess_mm + C(stadium_id, Treatment('FB'))")
        m = smf.ols(f, data=d).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d["date"])[0]})
        ci = m.conf_int()
        for term in m.params.index:
            out.append(dict(window=w, term=term, coef=m.params[term], se=m.bse[term],
                            ci_low=ci.loc[term, 0], ci_high=ci.loc[term, 1], p=m.pvalues[term],
                            n=int(m.nobs), r2=m.rsquared))
    return pd.DataFrame(out)


def main():
    eff, base = match_table()
    panel = pd.read_csv(INTERIM / "cell_panel.csv")
    tc = pd.read_parquet(INTERIM / "traffic_cells.parquet", columns=["datetime_local", "geohash", "stadium_id", "avg_speed"])
    st = stadium_types(panel, tc)
    st.to_csv(PROCESSED / "stadium_types.csv", index=False)
    base = base.merge(st[["stadium_id", "stadium_type"]], on="stadium_id", how="left")
    tests, groups, r01 = run_tests(eff, base)
    reg = regression(r01)

    tests.to_csv(PROCESSED / "exploratory_tests.csv", index=False)
    groups.to_csv(PROCESSED / "exploratory_groups.csv", index=False)
    reg.to_csv(PROCESSED / "exploratory_regression.csv", index=False)

    print("Örneklem:", base.match_id.nunique(), "maç (H1 ile aynı).",
          "Penceresinde sokağa çıkma kısıtlaması olan maç:", int(base.curfew_in_window.sum()),
          "| yağışlı pencere:", int(base.wet_window.sum()))
    print("\nStadyum tipi (H6):")
    print(st.to_string(index=False))
    show = tests[["hypothesis", "comparison", "window", "n_a", "n_b", "median_pct_a", "median_pct_b",
                  "effect_value", "ci_low", "ci_high", "p_raw", "q_bh_fdr"]].copy()
    print(f"\nKeşifsel testler ({len(tests)} test, tek BH-FDR ailesi; etki = % puan):")
    with pd.option_context("display.width", 200, "display.float_format", "{:.3g}".format):
        print(show.to_string(index=False))
        print("\nRegresyon (diff_pct, stadyum sabit etkili, SE maç tarihine göre kümelenmiş):")
        keep = reg[~reg.term.str.startswith("C(stadium") & (reg.term != "Intercept")]
        print(keep[["window", "term", "coef", "ci_low", "ci_high", "p", "n"]].to_string(index=False))
    print(f"\nq < 0.05 olan keşifsel test: {int(tests.significant_q05.sum())} / {len(tests)}")


if __name__ == "__main__":
    main()
