"""
Faz 1 raporu için İngilizce grafikler ve betimsel tablolar.

Çalıştırma sırası (proje kökünden):
    python src/build_dataset.py merge
    python src/build_dataset.py events
    python src/analyze_h1.py            (Emre: h1_*.csv, placebo_*.csv)
    python src/analyze_exploratory.py   (exploratory_*.csv)
    python src/make_figures.py          (bu dosya)

Grafikler reports/figures/fig*.png (rapor için 200 dpi), tablolar data/processed/descriptive_*.csv.
Bu script yeni bir test yapmaz, sadece diğer scriptlerin çıktılarını çizer ve özetler.
Emre'nin Türkçe grafikleri (h1_*.png) aynı kalır; buradakiler aynı sayıların İngilizce sürümüdür.
"""

from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle
import numpy as np
import pandas as pd

from build_dataset import INTERIM, PROCESSED, ROOT
from collect_ibb import STADIUMS
from geo_utils import decode_bbox

FIG = ROOT / "reports" / "figures"
WINDOWS = ["pre", "during", "post"]
WLABEL = {"pre": "Pre-match\n(−3…−1 h)", "during": "During\n(0…+1 h)", "post": "Post-match\n(+2…+3 h)"}
NAMES = {"FB": "Fenerbahçe (Kadıköy)", "BJK": "Beşiktaş (Dolmabahçe)", "GS": "Galatasaray (Seyrantepe)",
         "IBFK": "Başakşehir", "KAS": "Kasımpaşa"}
ORDER = ["FB", "BJK", "GS", "IBFK", "KAS"]

# Renkler: dataviz referans paleti (kategorik sıra: mavi, turuncu, aqua), halkalar için tek tonlu mavi rampa.
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
RING = {0: "#184f95", 1: "#3987e5", 2: "#86b6ef"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": False, "figure.facecolor": "white", "savefig.facecolor": "white",
})


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("  yazıldı:", f"reports/figures/{name}.png")


# ------------------------------------------------------------------ Şekil 1: hücre haritası
def fig_cell_map(panel):
    fig, axes = plt.subplots(1, 5, figsize=(15, 3.6))
    for ax, sid in zip(axes, ORDER):
        cells = panel[panel.stadium_id == sid]
        for r in cells.itertuples():
            la0, la1, lo0, lo1 = decode_bbox(r.geohash)
            if r.in_panel:
                ax.add_patch(Rectangle((lo0, la0), lo1 - lo0, la1 - la0, facecolor=RING[r.ring],
                                       edgecolor="white", linewidth=1.5))
            else:
                ax.add_patch(Rectangle((lo0, la0), lo1 - lo0, la1 - la0, facecolor="#f0efec",
                                       edgecolor="#b5b3ad", linewidth=0.8, hatch="////"))
        lat, lon = STADIUMS[sid]
        ax.plot(lon, lat, marker="*", markersize=13, color=ORANGE, markeredgecolor="white", markeredgewidth=1)
        ax.set_aspect(1 / np.cos(np.radians(lat)))
        ax.autoscale_view()
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_visible(False)
        n = cells[cells.in_panel].groupby("ring").size().reindex([0, 1, 2], fill_value=0)
        ax.set_title(f"{NAMES[sid]}\npanel cells: {n[0]} / {n[1]} / {n[2]}", fontsize=9.5, color=INK)
    handles = [Patch(color=RING[k], label=f"Ring {k}") for k in (0, 1, 2)] + [
        Patch(facecolor="#f0efec", edgecolor="#b5b3ad", hatch="////", label="Excluded (<80% of hours)"),
        plt.Line2D([], [], marker="*", color=ORANGE, linestyle="", markersize=12, label="Stadium")]
    fig.legend(handles=handles, loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    save(fig, "fig1_cell_map")


# ------------------------------------------------------------------ Şekil 2: aylık kapsam
def fig_coverage(cov):
    cov = cov.copy()
    cov["month"] = pd.to_datetime(cov.ym.astype(str), format="%Y%m")
    cov["share"] = 100 * cov.hours_present / cov.hours_expected
    fig, ax = plt.subplots(figsize=(11, 3.2))
    colors = [ORANGE if s < 90 else BLUE for s in cov.share]
    ax.bar(cov.month, cov.share, width=24, color=colors, edgecolor="white", linewidth=0.5)
    ax.axhline(90, color=INK2, linestyle=":", linewidth=1)
    ax.axvline(pd.Timestamp("2020-08-01"), color=INK2, linestyle="--", linewidth=1)
    ax.text(pd.Timestamp("2020-08-20"), 104, "analysis period starts (1 Aug 2020)", fontsize=8, color=INK2)
    for r in cov[cov.share < 80].itertuples():
        ax.text(r.month, r.share + 2, f"{r.share:.0f}%", ha="center", fontsize=7.5, color=INK,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
    ax.set_ylim(0, 112)
    ax.set_ylabel("Hours with data (%)")
    ax.yaxis.grid(True, color=GRID, linewidth=0.8); ax.set_axisbelow(True)
    ax.legend(handles=[Patch(color=BLUE, label="≥ 90% of hours"), Patch(color=ORANGE, label="< 90% of hours")],
              loc="lower left", bbox_to_anchor=(0, 1.0), frameon=False, ncol=2)
    save(fig, "fig2_coverage")


# ------------------------------------------------------------------ Şekil 3: H1 + placebo
def fig_h1_placebo(h1, placebo):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    series = [("Real match", h1[h1.scenario == "h1_primary"], BLUE, "o", 0.0),
              ("Placebo −24 h", placebo[placebo.scenario == "placebo_minus24"], ORANGE, "s", -0.22),
              ("Placebo +24 h", placebo[placebo.scenario == "placebo_plus24"], AQUA, "D", 0.22)]
    for ax, metric, unit in zip(axes, ["diff_kmh", "diff_pct"], ["km/h", "%"]):
        for label, d, color, mk, off in series:
            s = d[d.metric == metric].set_index("window").reindex(WINDOWS)
            y = np.arange(3)[::-1] + off
            ax.errorbar(s["median"], y, xerr=[s["median"] - s.ci_low, s.ci_high - s["median"]], fmt=mk,
                        color=color, markersize=7, capsize=3, linewidth=1.6,
                        label=f"{label} (n={int(s.n_matches.min())})")
        ax.axvline(0, color=INK2, linestyle="--", linewidth=1)
        ax.set_yticks(np.arange(3)[::-1], [WLABEL[w] for w in WINDOWS])
        ax.set_xlabel(f"Match day − control baseline ({unit})")
        ax.xaxis.grid(True, color=GRID, linewidth=0.8); ax.set_axisbelow(True)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 1.06))
    fig.tight_layout()
    save(fig, "fig3_h1_placebo")


# ------------------------------------------------------------------ Şekil 4: saatlik eğriler
def fig_hourly(hs):
    fig, axes = plt.subplots(2, 1, figsize=(9, 6.2), sharex=True, gridspec_kw={"height_ratios": [1, 1]})
    a, b = axes
    a.plot(hs.rel_hour, hs.match_speed_median, color=BLUE, marker="o", linewidth=2, label="Match day (median)")
    a.plot(hs.rel_hour, hs.baseline_median, color=ORANGE, marker="s", linestyle="--", linewidth=2,
           label="Control-day baseline (median)")
    a.set_ylabel("Speed (km/h)")
    a.legend(frameon=False, loc="upper left")
    b.fill_between(hs.rel_hour, hs.ci_low, hs.ci_high, color=BLUE, alpha=0.18, linewidth=0)
    b.plot(hs.rel_hour, hs.diff_median, color=BLUE, marker="o", linewidth=2)
    b.axhline(0, color=INK2, linestyle="--", linewidth=1)
    b.set_ylabel("Paired difference (km/h)")
    b.set_xlabel("Hour relative to kick-off (0 = hour containing kick-off)")
    b.set_xticks(range(-6, 7))
    for ax in axes:
        for lo, hi in [(-3.5, -0.5), (-0.5, 1.5), (1.5, 3.5)]:
            ax.axvspan(lo, hi, color="#f0efec" if lo != -0.5 else "#e4e3df", alpha=0.6, linewidth=0, zorder=0)
        ax.yaxis.grid(True, color=GRID, linewidth=0.8); ax.set_axisbelow(True)
    for x, t in [(-2, "pre"), (0.5, "during"), (2.5, "post")]:
        a.text(x, a.get_ylim()[1], t, ha="center", va="bottom", fontsize=8.5, color=INK2)
    fig.text(0.5, -0.01, f"Ring 0–1, H1 sample; n = {int(hs.n_matches.min())}–{int(hs.n_matches.max())} matches "
             "per hour. Band: pointwise 95% bootstrap CI.", ha="center", fontsize=8.5, color=INK2)
    fig.tight_layout()
    save(fig, "fig4_hourly_curves")


# ------------------------------------------------------------------ Şekil 5: stadyumlara göre
def fig_stadium(eff):
    d = eff[(eff.ring_group == "r01") & (eff.eligible_h1 == 1) & (eff.window == "post")]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    rng = np.random.default_rng(1)
    for i, sid in enumerate(ORDER):
        v = d.loc[d.stadium_id == sid, "diff_pct"].to_numpy()
        ax.scatter(i + rng.uniform(-0.18, 0.18, len(v)), v, s=12, color=BLUE, alpha=0.45, linewidths=0)
        q1, med, q3 = np.percentile(v, [25, 50, 75])
        ax.plot([i - 0.28, i + 0.28], [med, med], color=INK, linewidth=2.2)
        ax.add_patch(Rectangle((i - 0.28, q1), 0.56, q3 - q1, fill=False, edgecolor=INK2, linewidth=1))
        ax.text(i + 0.32, med, f"{med:.1f}%", va="center", fontsize=8.5, color=INK)
    ax.axhline(0, color=INK2, linestyle="--", linewidth=1)
    ax.set_xticks(range(5), [f"{NAMES[s].replace(' (', chr(10) + '(')}\nn={int((d.stadium_id == s).sum())}" for s in ORDER],
                  fontsize=8.5)
    ax.set_ylabel("Post-match difference (%)")
    ax.yaxis.grid(True, color=GRID, linewidth=0.8); ax.set_axisbelow(True)
    ax.set_ylim(max(d.diff_pct.min() - 3, -70), min(d.diff_pct.max() + 3, 50))
    save(fig, "fig5_stadium_post")


# ------------------------------------------------------------------ Şekil 6: keşifsel karşılaştırmalar
def fig_exploratory(tests):
    t = tests[tests.window == "post"].copy()
    label = {
        "H2": "H2 derby − non-derby", "H3": "H3 weekday evening − weekend",
        "H5": "H5 no fans (2020-21) − fans", "H6": "H6 highway − urban stadium",
        "E1": "E1 kick-off 20–21h − 13–17h", "E2": "E2 wet − dry window"}
    t["lab"] = [label.get(h, f"H4 {c.split(' (')[0].replace(' vs ', ' − ')} (paired)")
                for h, c in zip(t.hypothesis, t.comparison)]
    t = t.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    y = np.arange(len(t))
    for yi, r in zip(y, t.itertuples()):
        sig = r.q_bh_fdr < 0.05
        ax.errorbar(r.effect_value, yi, xerr=[[r.effect_value - r.ci_low], [r.ci_high - r.effect_value]],
                    fmt="o", color=BLUE if sig else "#9b9a95", markersize=7, capsize=3, linewidth=1.6,
                    markerfacecolor=BLUE if sig else "white")
        ax.text(1.0, yi, f"  q={r.q_bh_fdr:.2g}", transform=ax.get_yaxis_transform(),
                va="center", fontsize=8, color=INK2)
    ax.axvline(0, color=INK2, linestyle="--", linewidth=1)
    ax.set_yticks(y, t.lab)
    ax.set_xlabel("Difference in post-match effect (percentage points)")
    ax.xaxis.grid(True, color=GRID, linewidth=0.8); ax.set_axisbelow(True)
    ax.legend(handles=[plt.Line2D([], [], marker="o", color=BLUE, linestyle="", label="q < 0.05 (BH-FDR)"),
                       plt.Line2D([], [], marker="o", color="#9b9a95", markerfacecolor="white", linestyle="",
                                  label="not significant")], frameon=False, loc="lower left", fontsize=8.5)
    save(fig, "fig6_exploratory_post")


# ------------------------------------------------------------------ betimsel tablolar
def descriptive_tables(eff, audit, panel):
    # Maç akışı: 425 iç saha maçından H1 örneklemine
    a = audit.copy()
    funnel = a.groupby("stadium_id").agg(
        home_matches=("match_id", "size"),
        window_coverage_ok=("match_coverage", lambda s: int((s >= 0.8).sum())),
        retained_3plus_controls=("retained", "sum"),
        overlap_same_day=("overlap_same_day", lambda s: int(s[a.loc[s.index, "retained"] == 1].sum())),
        h1_sample=("eligible_h1", "sum")).reindex(ORDER)
    funnel.loc["Total"] = funnel.sum()
    funnel.to_csv(PROCESSED / "descriptive_match_funnel.csv")
    print("\nMaç akışı (stadyum bazında):\n", funnel.to_string())

    # Panel hücre sayıları
    cells = panel[panel.in_panel].pivot_table(index="stadium_id", columns="ring", values="geohash",
                                              aggfunc="count", fill_value=0).reindex(ORDER)
    cells["total"] = cells.sum(axis=1)
    cells.to_csv(PROCESSED / "descriptive_panel_cells.csv")

    # Analiz veri seti: değişken özetleri
    ad = pd.read_parquet(PROCESSED / "analysis_dataset.parquet")
    num = [c for c in ["avg_speed", "min_speed", "max_speed", "n_vehicles", "temperature_2m", "precipitation",
                       "wind_speed_10m"] if c in ad]
    desc = ad[num].describe(percentiles=[0.25, 0.5, 0.75]).T
    desc["missing"] = ad[num].isna().sum()
    desc.to_csv(PROCESSED / "descriptive_variables.csv")
    print("\nanalysis_dataset:", f"{len(ad):,} satır,", ad.geohash.nunique(), "hücre,", ad.shape[1], "sütun")
    print(desc[["count", "mean", "std", "min", "50%", "max", "missing"]].round(2).to_string())

    # Maç günü vs diğer günler, maç saatleri civarı (betimsel)
    md = eff[(eff.ring_group == "r01") & (eff.eligible_h1 == 1)].groupby(["stadium_id", "window"]).agg(
        match_speed=("match_speed", "median"), baseline=("baseline", "median"),
        diff_kmh=("diff_kmh", "median"), diff_pct=("diff_pct", "median"), n=("match_id", "nunique"))
    md.to_csv(PROCESSED / "descriptive_stadium_windows.csv")


def main():
    panel = pd.read_csv(INTERIM / "cell_panel.csv")
    eff = pd.read_csv(PROCESSED / "match_effects.csv", parse_dates=["kickoff_local"])
    audit = pd.read_csv(INTERIM / "control_days_audit.csv")
    print("Grafikler:")
    fig_cell_map(panel)
    fig_coverage(pd.read_csv(INTERIM / "ibb_coverage.csv"))
    h1 = pd.read_csv(PROCESSED / "h1_tests.csv")
    fig_h1_placebo(h1, pd.read_csv(PROCESSED / "placebo_tests.csv"))
    fig_hourly(pd.read_csv(PROCESSED / "h1_hourly_summary.csv"))
    fig_stadium(eff)
    fig_exploratory(pd.read_csv(PROCESSED / "exploratory_tests.csv"))
    descriptive_tables(eff, audit, panel)


if __name__ == "__main__":
    main()
