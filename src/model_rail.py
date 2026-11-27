r"""
model_rail.py - Maç günü stadyuma yakın raylı sistem istasyonlarında yolcu artışı (toplu taşıma eki).

Çalıştırma (proje kökünden, .venv aktifken; önce bir kez: python src/collect_rail.py):
    python src/model_rail.py

Soru: Taraftarın ne kadarı raylı sistemi kullanıyor? Yol trafiğindeki yavaşlamayla birlikte okununca, maç
talebinin bir kısmının yoldan raya kaydığını gösterir (mekanizma).

Veri: data/external/rail_istasyon_gunluk_2021_2025.csv (collect_rail.py). İstasyon x gün GİRİŞ sayısı.
Tasarım: H1 ile aynı mantık, gün düzeyinde.
  - Maç günü değeri: o gün istasyon grubuna giren yolcu (grubun bütün istasyonlarının verisi olmalı).
  - Kontrol: Faz 1 kontrol günleri (control_days.csv: aynı haftanın günü, +-1-4 hafta, tatil ve maç günleri yok).
    Ayrıca o stadyumda başka etkinlik olan günler (events.csv), İBB UYM duyurularından bulunan başka futbol
    günleri ve şehir çapındaki etkinlikler (maraton) kontrol olamaz. En az 3 kontrol günü, MEDYAN.
  - Fark: delta = maç günü - kontrol medyanı (fazladan giren kişi), rel = maç günü / kontrol - 1.
  - Plasebo / olay çalışması: aynı hesap maçtan 3 gün önce .. 3 gün sonra (kontrol günleri de aynı kadar
    kaydırılır). Etki sadece maç gününde olmalı.
  - Test: log(maç/kontrol) için Wilcoxon işaretli sıra testi (iki yönlü) ve işaret testi; 5 ana istasyon
    grubu için Holm düzeltmesi.
  - Komşu günlere göre test (asıl karar): maç günü log oranı - (bir gün önce + bir gün sonra) / 2. Komşu
    günlerde de görülen küçük kaymayı çıkarır; aynı Wilcoxon + Holm.
  - Seyirci payı: delta / seyirci (Wikipedia seyirci sayısı olan maçlar). Kaba bir oran: girişler sayılıyor,
    çıkışlar sayılmıyor; maça gitmeyen ama o gün gelen yolcular da içinde.
Sadece seyircili maçlar (fans_allowed = 1). Veri 2021'de başladığı için dönem Ağustos 2021 - Ocak 2025.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import INTERIM, PROCESSED, ROOT, load_matches  # noqa: E402
from collect_rail import SNAPSHOT, STATIONS  # noqa: E402

REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
SEED = 20261127
MIN_CONTROLS = 3
SHIFTS = [-3, -2, -1, 0, 1, 2, 3]
PRIMARY = {"GS": "GS_seyrantepe", "FB": "FB_sogutlucesme", "BJK": "BJK_kabatas", "KAS": "KAS_sishane",
           "IBFK": "IBFK_m3"}
GROUP_LABEL = {
    "GS_seyrantepe": "GS: Seyrantepe (M2, 3 istasyon)",
    "GS_sanayi": "GS: Sanayi Mah. (M2)",
    "FB_sogutlucesme": "FB: Söğütlüçeşme (Marmaray)",
    "FB_kadikoy": "FB: Kadıköy (M4)",
    "FB_ayrilikcesme": "FB: Ayrılıkçeşme (M4 + Marmaray)",
    "BJK_kabatas": "BJK: Kabataş (T1 + F1)",
    "BJK_taksim": "BJK: Taksim (M2 + F1)",
    "BJK_macka": "BJK: Maçka (teleferik)",
    "KAS_sishane": "KAS: Şişhane + Tünel",
    "IBFK_m3": "IBFK: Metrokent + Onurkent (M3)",
}
STADIUM_ORDER = ["GS", "FB", "BJK", "KAS", "IBFK"]


# ---------------------------------------------------------------------------
# Veri
# ---------------------------------------------------------------------------
def load_rail(path: Path = SNAPSHOT) -> pd.DataFrame:
    if not path.exists():
        sys.exit(f"{path.relative_to(ROOT)} yok. Önce: python src/collect_rail.py")
    r = pd.read_csv(path, parse_dates=["date"])
    unknown = set(r.station_number) - set(STATIONS)
    if unknown:
        sys.exit(f"{path.name}: tanınmayan istasyon kodu {sorted(unknown)}")
    return r


def groups_of() -> dict[str, list[str]]:
    g: dict[str, list[str]] = {}
    for st, (_, grp, *_rest) in STATIONS.items():
        g.setdefault(grp, []).append(st)
    return g


def daily_groups(r: pd.DataFrame) -> pd.DataFrame:
    """Gün x grup tablosu: grubun istasyonlarına giren yolcu toplamı (hatlar toplanır). Grubun bir istasyonunun
    o gün verisi yoksa grup değeri boş (NaN) kalır; böylece eksik istasyon sahte bir düşüş gibi görünmez."""
    st = r.groupby(["date", "station_number"]).passages.sum().unstack("station_number")
    days = pd.date_range(r.date.min(), r.date.max(), freq="D")
    st = st.reindex(days)
    out = {}
    for grp, sts in groups_of().items():
        cols = [s for s in sts if s in st.columns]
        if len(cols) < len(sts):
            out[grp] = pd.Series(np.nan, index=days)
            continue
        sub = st[cols]
        out[grp] = sub.sum(axis=1).where(sub.notna().all(axis=1))
    g = pd.DataFrame(out)
    g.index.name = "date"
    return g


def coverage_table(r: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for st, (sid, grp, primary, name, dist) in STATIONS.items():
        x = r[r.station_number == st]
        rows.append(dict(station_number=st, station=name, stadium_id=sid, group=grp, primary=primary, dist_km=dist,
                         first=x.date.min(), last=x.date.max(), days=x.date.nunique(),
                         mean_daily=round(x.groupby("date").passages.sum().mean()) if len(x) else np.nan))
    cov = pd.DataFrame(rows)
    gd = pd.DataFrame(dict(group_days=g.notna().sum(), group_first=g.apply(pd.Series.first_valid_index)))
    return cov.merge(gd, left_on="group", right_index=True, how="left")


def ordered(df: pd.DataFrame) -> pd.DataFrame:
    """Önce ana gruplar, sonra ikincil gruplar; ikisi de GS, FB, BJK, KAS, IBFK sırasıyla."""
    o = df.stadium_id.map({s: i for i, s in enumerate(STADIUM_ORDER)})
    return df.assign(_p=~df.primary.astype(bool), _o=o).sort_values(["_p", "_o", "group"]).drop(columns=["_p", "_o"])


def clear_stadiums(summary: pd.DataFrame, alpha: float = 0.05) -> set:
    """Ana istasyon grubunda maç günü artışı komşu günlerden de ayrışan (Holm p < alpha) stadyumlar."""
    if "adj_p_holm" not in summary:
        return set()
    s = summary[summary.primary & (summary["shift"] == 0)]
    return set(s[s.adj_p_holm < alpha].stadium_id)


def blackout_dates(inp_events: pd.DataFrame | None, matches: pd.DataFrame, extra: set | None = None) -> set:
    """(stadyum, gün) çiftleri: kontrol günü olamaz ve olay çalışmasında kaydırılmış maç günü olarak da
    kullanılmaz. Bizim iç saha maçlarımız + events.csv (ortak hücreli komşu dahil, model_h1 ile aynı) +
    şehir çapındaki etkinlikler (maraton: her stadyum) + verilen ek günler (UYM'den bulunan futbol günleri)."""
    from model_h1 import stadium_event_dates
    out = {(r.stadium_id, r.date) for r in matches.itertuples(index=False)}
    out |= stadium_event_dates(inp_events)
    if inp_events is not None:
        city = inp_events[~inp_events.stadium_id.isin(STADIUM_ORDER)]
        for d in pd.to_datetime(city.start_local).dt.normalize():
            out |= {(s, d) for s in STADIUM_ORDER}
    return out | (extra or set())


def uym_football_dates(m: pd.DataFrame) -> set:
    """İBB UYM duyurularından bulunan, matches.csv'de olmayan futbol günleri (model_closures). Dosya yoksa boş."""
    try:
        import model_closures as mc
        from model_h1 import SHARED
        u = mc.link_match_closures(mc.classify(mc.load_closures()), m)
        return {(s, pd.Timestamp(d).normalize()) for s, d in mc.other_football_dates(u, SHARED)}
    except (SystemExit, FileNotFoundError) as e:  # anlık görüntü yoksa ek analiz yine çalışsın
        print(f"  ! UYM futbol günleri okunamadı ({e}); sadece events.csv kullanılıyor.")
        return set()


def concert_dates() -> set:
    """(stadyum, gün): stadyumun halka 0-2'sindeki bir mekanda konser (model_concerts). Sağlamlık testi için."""
    try:
        import model_concerts as mcon
        lk = mcon.load_concerts().merge(mcon.venue_links()[["venue_key", "stadium_id"]], on="venue_key")
        return {(r.stadium_id, pd.Timestamp(r.date).normalize()) for r in lk.itertuples(index=False)}
    except (SystemExit, FileNotFoundError) as e:
        print(f"  ! Konser günleri okunamadı ({e}).")
        return set()


# ---------------------------------------------------------------------------
# Maç başına etki
# ---------------------------------------------------------------------------
def match_effects(g: pd.DataFrame, m: pd.DataFrame, controls: pd.DataFrame, blackout: set,
                  shifts=SHIFTS, stat: str = "median") -> pd.DataFrame:
    """Her maç x istasyon grubu x kaydırma için maç günü değeri, kontrol değeri ve fark."""
    ctrl = controls.assign(control_date=pd.to_datetime(controls.control_date)).groupby("match_id").control_date \
        .apply(list).to_dict()
    gmap = groups_of()
    by_st: dict[str, list[str]] = {}
    for grp in gmap:
        by_st.setdefault(STATIONS[gmap[grp][0]][0], []).append(grp)
    rows = []
    for r in m.itertuples(index=False):
        cds = ctrl.get(r.match_id, [])
        for grp in by_st.get(r.stadium_id, []):
            for s in shifts:
                day = r.date + pd.Timedelta(days=s)
                if s != 0 and (r.stadium_id, day) in blackout:
                    continue                      # kaydırılmış gün başka bir maç / etkinlik günü
                if day not in g.index or pd.isna(g.at[day, grp]):
                    continue
                vals = []
                for c in cds:
                    cd = c + pd.Timedelta(days=s)
                    if (r.stadium_id, c) in blackout or (r.stadium_id, cd) in blackout or cd not in g.index:
                        continue
                    v = g.at[cd, grp]
                    if pd.notna(v) and v > 0:
                        vals.append(float(v))
                if len(vals) < MIN_CONTROLS:
                    continue
                v0 = float(g.at[day, grp])
                c0 = float(np.median(vals)) if stat == "median" else float(np.mean(vals))
                rows.append(dict(match_id=r.match_id, stadium_id=r.stadium_id, season=r.season, date=r.date,
                                 kickoff_hour=r.kickoff_local.hour, is_derby=r.is_derby, group=grp,
                                 primary=PRIMARY.get(r.stadium_id) == grp, shift=s, day_value=v0, control=c0,
                                 n_controls=len(vals), delta=v0 - c0, rel_pct=100 * (v0 / c0 - 1),
                                 log_ratio=np.log(max(v0, 1) / c0)))
    return pd.DataFrame(rows)


def holm(p: pd.Series) -> pd.Series:
    from statsmodels.stats.multitest import multipletests
    ok = p.notna()
    out = pd.Series(np.nan, index=p.index)
    if ok.any():
        out[ok] = multipletests(p[ok], method="holm")[1]
    return out


def summarize(e: pd.DataFrame, rng: np.random.Generator, n_boot: int = 2000) -> pd.DataFrame:
    from scipy.stats import binomtest, wilcoxon
    rows = []
    for (grp, s), d in e.groupby(["group", "shift"]):
        dl, lr = d.delta.to_numpy(), d.log_ratio.to_numpy()
        boot = np.array([dl[rng.integers(0, len(dl), len(dl))].mean() for _ in range(n_boot)])
        bl = np.array([np.median(lr[rng.integers(0, len(lr), len(lr))]) for _ in range(n_boot)])
        k = int((dl > 0).sum())
        rows.append(dict(group=grp, label=GROUP_LABEL[grp], stadium_id=d.stadium_id.iloc[0],
                         primary=bool(d.primary.iloc[0]), shift=s, n_matches=len(d), mean_control=d.control.mean(),
                         mean_delta=dl.mean(), delta_low=np.quantile(boot, .025), delta_high=np.quantile(boot, .975),
                         median_delta=np.median(dl), median_rel_pct=100 * np.expm1(np.median(lr)),
                         rel_low=100 * np.expm1(np.quantile(bl, .025)), rel_high=100 * np.expm1(np.quantile(bl, .975)),
                         share_higher=k / len(dl), p_sign=binomtest(k, len(dl), .5).pvalue,
                         p_wilcoxon=wilcoxon(lr).pvalue if len(lr) >= 6 and np.any(lr != 0) else np.nan))
    out = pd.DataFrame(rows)
    out["p_holm"] = np.nan
    key = out.primary & (out["shift"] == 0)
    out.loc[key, "p_holm"] = holm(out.loc[key, "p_wilcoxon"]).to_numpy()
    adj = summarize_adjusted(e, rng, n_boot)
    if len(adj):
        out = out.merge(adj.assign(shift=0), on=["group", "shift"], how="left")
    return out.sort_values(["stadium_id", "group", "shift"]).reset_index(drop=True)


def neighbor_adjusted(e: pd.DataFrame) -> pd.DataFrame:
    """Maç başına: maç günü log oranı - komşu günlerin (bir gün önce ve bir gün sonra) log oranlarının ortalaması.
    Komşu günlerde de küçük bir kayma varsa (ör. 3-4 günün medyanı olan kontrol değerinin küçük örnek yanlılığı)
    bu fark onu çıkarır; kalan kısım sadece maç gününe ait artıştır. Komşu günlerden en az biri gerekir."""
    cols = ["match_id", "stadium_id", "group", "adj_log_ratio"]
    if e.empty or not (e["shift"] == 0).any():
        return pd.DataFrame(columns=cols)
    w = e.pivot_table(index=["match_id", "stadium_id", "group"], columns="shift", values="log_ratio")
    nb = w.reindex(columns=[-1, 1]).mean(axis=1)
    return (w[0] - nb).dropna().rename("adj_log_ratio").reset_index()[cols]


def summarize_adjusted(e: pd.DataFrame, rng: np.random.Generator, n_boot: int = 2000) -> pd.DataFrame:
    """Komşu günlere göre artış: medyan (%), bootstrap %95 GA, Wilcoxon (iki yönlü), ana gruplar için Holm."""
    from scipy.stats import wilcoxon
    d = neighbor_adjusted(e)
    rows = []
    for grp, x in d.groupby("group"):
        a = x.adj_log_ratio.to_numpy()
        bl = np.array([np.median(a[rng.integers(0, len(a), len(a))]) for _ in range(n_boot)])
        rows.append(dict(group=grp, adj_n=len(a), adj_rel_pct=100 * np.expm1(np.median(a)),
                         adj_low=100 * np.expm1(np.quantile(bl, .025)), adj_high=100 * np.expm1(np.quantile(bl, .975)),
                         adj_share_higher=float((a > 0).mean()),
                         adj_p_wilcoxon=wilcoxon(a).pvalue if len(a) >= 6 and np.any(a != 0) else np.nan))
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["adj_p_holm"] = np.nan
    prim = out.group.isin(PRIMARY.values())
    out.loc[prim, "adj_p_holm"] = holm(out.loc[prim, "adj_p_wilcoxon"]).to_numpy()
    return out


def attendance() -> pd.DataFrame | None:
    p = INTERIM / "attendance.csv"
    if not p.exists():
        return None
    a = pd.read_csv(p, dtype={"match_id": str})
    return a[a.attendance_source == "wikipedia"][["match_id", "attendance"]].dropna()


def rail_share(e: pd.DataFrame, att: pd.DataFrame | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ana gruplarda maç günü fazladan giren yolcu / seyirci. Ayrıca stadyum içinde delta ~ seyirci eğimi
    (fazladan seyirci başına fazladan yolcu), HC1 sağlam standart hata."""
    import statsmodels.formula.api as smf
    d = e[e.primary & (e["shift"] == 0)]
    if att is None:
        return pd.DataFrame(), d.assign(attendance=np.nan, share=np.nan)
    d = d.merge(att, on="match_id", how="left")
    d["share"] = d.delta / d.attendance
    rows = []
    for sid, x in d.dropna(subset=["attendance"]).groupby("stadium_id"):
        row = dict(stadium_id=sid, group=x.group.iloc[0], n_matches=len(x), median_attendance=x.attendance.median(),
                   median_delta=x.delta.median(), median_share=x.share.median(), share_q25=x.share.quantile(.25),
                   share_q75=x.share.quantile(.75), slope=np.nan, slope_low=np.nan, slope_high=np.nan)
        if len(x) >= 8 and x.attendance.std() > 0:
            res = smf.ols("delta ~ attendance", data=x).fit(cov_type="HC1")
            ci = res.conf_int().loc["attendance"]
            row.update(slope=res.params["attendance"], slope_low=ci[0], slope_high=ci[1])
        rows.append(row)
    sh = pd.DataFrame(rows)
    if len(sh):
        sh["order"] = sh.stadium_id.map({s: i for i, s in enumerate(STADIUM_ORDER)})
        sh = sh.sort_values("order").drop(columns="order").reset_index(drop=True)
    return sh, d


def traffic_table(summary: pd.DataFrame, share: pd.DataFrame) -> pd.DataFrame:
    """Stadyum düzeyinde: yolda maç sonrası etki (model_h1_stadium.csv) ve raylı sistemdeki artış yan yana."""
    p = PROCESSED / "model_h1_stadium.csv"
    s0 = summary[summary.primary & (summary["shift"] == 0)].set_index("stadium_id")
    rows = []
    tr = pd.read_csv(p) if p.exists() else None
    for sid in STADIUM_ORDER:
        if sid not in s0.index:
            continue
        row = dict(stadium_id=sid, station_group=s0.at[sid, "label"], rail_extra=s0.at[sid, "mean_delta"],
                   rail_rel_pct=s0.at[sid, "median_rel_pct"], rail_share_higher=s0.at[sid, "share_higher"])
        if len(share) and sid in set(share.stadium_id):
            x = share.set_index("stadium_id").loc[sid]
            row.update(median_attendance=x.median_attendance, rail_share_of_fans=x.median_share)
        if tr is not None:
            t = tr[(tr.stadium_id == sid) & (tr.window == "post")]
            if len(t):
                row.update(road_post_pct=t.effect_pct.iloc[0], road_post_low=t.effect_pct_low.iloc[0],
                           road_post_high=t.effect_pct_high.iloc[0])
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Şekil ve rapor
# ---------------------------------------------------------------------------
def make_figure(summary: pd.DataFrame) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker  # noqa: F401
    FIGURES.mkdir(parents=True, exist_ok=True)
    s = summary[summary.primary]
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    colors = {"GS": "#c0392b", "FB": "#1f3a93", "BJK": "#222222", "KAS": "#7f8c8d", "IBFK": "#e67e22"}
    for i, sid in enumerate(STADIUM_ORDER):
        x = s[s.stadium_id == sid].sort_values("shift")
        if not len(x):
            continue
        off = (i - 2) * 0.07
        ax.errorbar(x["shift"] + off, x.median_rel_pct, yerr=[x.median_rel_pct - x.rel_low, x.rel_high - x.median_rel_pct],
                    marker="o", ms=4, lw=1.4, capsize=2, color=colors[sid], label=x.label.iloc[0])
    ax.axhline(0, color="grey", lw=.8)
    ax.axvline(0, color="grey", lw=.6, ls=":")
    ax.set_yscale("symlog", linthresh=20)
    ax.set_yticks([-10, 0, 10, 20, 50, 100, 200])
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.0f}" if v else "0"))
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_xlabel("Maç gününe göre gün (0 = maç günü)")
    ax.set_ylabel("İstasyona giriş, kontrol günlerine göre (%)")
    ax.set_xticks(SHIFTS)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left")
    ax.set_title("Maç günü stadyuma yakın raylı sistem istasyonları (seyircili maçlar, medyan, %95 GA)", fontsize=9)
    fig.tight_layout()
    out = []
    for ext in ("png", "pdf"):
        p = FIGURES / f"rayli_olay_calismasi.{ext}"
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


def peq(p, name="p"):
    """Metin içinde: 'p < 0,0001' ya da 'p = 0,147'."""
    v = pf(p)
    return f"{name} {v}" if v.startswith("<") else f"{name} = {v}"


def write_report(cov, summary, share, ttab, rob, info, figs) -> Path:
    s0 = summary[summary["shift"] == 0]
    L = []
    L.append("# Raylı sistem eki: maç günü stadyuma yakın istasyonlarda yolcu artışı\n")
    L.append("`src/model_rail.py` tarafından üretildi. Veri: İBB Açık Veri, \"Raylı Sistemler İstasyon Bazlı Yolcu ve "
             "Yolculuk Sayıları\" (günlük, istasyon bazında; `collect_rail.py`, anlık görüntü "
             "`data/external/rail_istasyon_gunluk_2021_2025.csv`). Sayılar istasyona GİRİŞ (kart basma); çıkışlar sayılmıyor.\n")
    L.append("## Yöntem\n")
    L.append(f"- Seyircili {info['n_matches']} iç saha maçı (Ağustos 2021 - Ocak 2025; raylı sistem verisi 2021'de başlıyor).")
    L.append("- Maç günü değeri: stadyuma yakın istasyon grubuna o gün giren yolcu. Kontrol: Faz 1 kontrol günleri "
             "(aynı haftanın günü, +-1-4 hafta). O stadyumda başka maç/etkinlik olan günler, İBB UYM duyurularından "
             "bulunan başka futbol günleri ve maraton günleri kontrol olamaz. En az 3 kontrol günü, medyan.")
    L.append("- Olay çalışması: aynı hesap maçtan 3 gün önce ile 3 gün sonra arası (kontrol günleri de aynı kadar "
             "kaydırılır). Etki gerçekse yalnız maç gününde görünmeli.")
    L.append("- Test: log(maç günü / kontrol) için Wilcoxon işaretli sıra testi (iki yönlü), 5 ana grup için Holm. "
             "Ortalama fark için bootstrap %95 güven aralığı (2.000 tekrar).")
    L.append("- Komşu günlere göre test (asıl karar bu): her maçta maç günü log oranından bir gün önce ve bir gün "
             "sonranın log oranlarının ortalaması çıkarılır. Komşu günlerde de küçük bir kayma olursa (ör. kontrol "
             "medyanı sadece 3-4 günden hesaplandığı için) bu fark onu temizler. Aynı Wilcoxon + Holm.\n")
    L.append("## İstasyonlar\n")
    L.append("| Stadyum | Grup | İstasyon | Uzaklık (km) | Ana grup | Gün sayısı | Günlük ort. giriş |")
    L.append("|---|---|---|---|---|---|---|")
    for r in cov.itertuples(index=False):
        L.append(f"| {r.stadium_id} | {r.group} | {r.station} | {tr(r.dist_km, 2)} | {'evet' if r.primary else 'hayır'} | "
                 f"{r.days} | {tr(r.mean_daily, 0)} |")
    L.append("")
    clear = clear_stadiums(summary)
    L.append("## Sonuç 1: maç günü yolcu artışı\n")
    L.append("| İstasyon grubu | Maç | Kontrol günü ort. | Fazladan giriş (ort.) [%95 GA] | Artış (medyan) [%95 GA] | "
             "Maç günü daha yüksek | Holm p | Komşu günlere göre artış (medyan) [%95 GA] | Komşu günlere göre p |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in ordered(s0).itertuples(index=False):
        p_adj = r.adj_p_holm if r.primary else r.adj_p_wilcoxon
        L.append(f"| {r.label}{' (ana)' if r.primary else ''} | {r.n_matches} | {tr(r.mean_control, 0)} | "
                 f"{tr(r.mean_delta, 0)} [{tr(r.delta_low, 0)}; {tr(r.delta_high, 0)}] | %{tr(r.median_rel_pct)} "
                 f"[{tr(r.rel_low)}; {tr(r.rel_high)}] | %{tr(100 * r.share_higher, 0)} | "
                 f"{pf(r.p_holm) if r.primary else '-'} | %{tr(r.adj_rel_pct)} [{tr(r.adj_low)}; {tr(r.adj_high)}] | "
                 f"{pf(p_adj)}{'' if r.primary else ' (düzeltmesiz)'} |")
    L.append("\nAna gruplarda p değerleri Holm düzeltmeli (5 grup). İkincil gruplar (daha uzak istasyonlar) sadece "
             "bilgi için, düzeltmesiz.")
    late = [(GROUP_LABEL[r.group], r.group_first) for r in cov.drop_duplicates("group").itertuples(index=False)
            if r.primary and pd.notna(r.group_first) and r.group_first > pd.Timestamp("2021-08-01")]
    for lab, first in late:
        L.append(f"{lab}: grubun bütün istasyonlarının verisi {first:%d.%m.%Y} tarihinde başlıyor; bu gruba "
                 "sadece o tarihten sonraki maçlar giriyor.")
    L.append("")
    L.append("## Sonuç 2: olay çalışması (ana gruplar, medyan artış %)\n")
    pv = summary[summary.primary].pivot(index="label", columns="shift", values="median_rel_pct")
    pv = pv.reindex([GROUP_LABEL[PRIMARY[sid]] for sid in STADIUM_ORDER if GROUP_LABEL[PRIMARY[sid]] in pv.index])
    L.append("| İstasyon grubu | " + " | ".join(f"{s:+d}" if s else "0 (maç)" for s in pv.columns) + " |")
    L.append("|---|" + "---|" * len(pv.columns))
    for lab, row in pv.iterrows():
        L.append(f"| {lab} | " + " | ".join(tr(v) for v in row) + " |")
    L.append("")
    for f in figs:
        if f.endswith(".png"):
            L.append(f"![Olay çalışması]({Path(f).relative_to('reports').as_posix()})\n")
    if len(share):
        L.append("## Sonuç 3: seyircinin ne kadarı raylı sistemle dönüyor? (kaba oran)\n")
        L.append("| Stadyum | Maç | Seyirci (medyan) | Fazladan giriş (medyan) | Fazladan giriş / seyirci (medyan) [çeyrekler] | "
                 "Eğim: seyirci başına fazladan giriş [%95 GA] |")
        L.append("|---|---|---|---|---|---|")
        for r in share.itertuples(index=False):
            L.append(f"| {r.stadium_id}{'' if r.stadium_id in clear else ' *'} | {r.n_matches} | "
                     f"{tr(r.median_attendance, 0)} | {tr(r.median_delta, 0)} | "
                     f"%{tr(100 * r.median_share, 0)} [%{tr(100 * r.share_q25, 0)}; %{tr(100 * r.share_q75, 0)}] | "
                     f"{tr(r.slope, 2)} [{tr(r.slope_low, 2)}; {tr(r.slope_high, 2)}] |")
        L.append("\nOran kaba: (1) sadece girişler sayılıyor, yani bu sayı aslında maçtan sonra stadyumun yanındaki "
                 "istasyondan binenler; maça raylı sistemle gelip başka yolla dönen seyirci görünmüyor. (2) Aynı gün "
                 "istasyona gelen ama maça gitmeyen yolcular da farkın içinde. (3) Seyirci sayısı Wikipedia'dan, her "
                 "maç için yok.")
        if set(share.stadium_id) - clear:
            L.append("\n\\* Bu stadyumda maç günü artışı komşu günlerden ayrışmıyor (Sonuç 1); oran gürültü, "
                     "yorumlanmamalı.")
        L.append("")
    if len(ttab):
        L.append("## Yol ve ray yan yana\n")
        L.append("| Stadyum | Raylı sistem: fazladan giriş (ort.) | Artış (medyan) | Seyirciye oranı | Yol: maç sonrası hız etkisi (M1) |")
        L.append("|---|---|---|---|---|")
        for r in ttab.itertuples(index=False):
            road = (f"%{tr(r.road_post_pct)} [{tr(r.road_post_low)}; {tr(r.road_post_high)}]"
                    if pd.notna(getattr(r, "road_post_pct", np.nan)) else "-")
            shr = getattr(r, "rail_share_of_fans", np.nan)
            ok = r.stadium_id in clear
            L.append(f"| {r.stadium_id}{'' if ok else ' *'} | {tr(r.rail_extra, 0)} | %{tr(r.rail_rel_pct)} | "
                     f"{'%' + tr(100 * shr, 0) if pd.notna(shr) and ok else '-'} | {road} |")
        if set(ttab.stadium_id) - clear:
            L.append("\n\\* Raylı sistemde maç günü artışı komşu günlerden ayrışmıyor.")
        L.append("")
    L.append("## Sağlamlık\n")
    L.append("| Senaryo | İstasyon grubu | Maç | Fazladan giriş (ort.) | Artış (medyan) |")
    L.append("|---|---|---|---|---|")
    for r in rob.itertuples(index=False):
        L.append(f"| {r.scenario} | {r.label} | {r.n_matches} | {tr(r.mean_delta, 0)} | %{tr(r.median_rel_pct)} |")
    L.append("")
    L.append("## Yorum ve sınırlar\n")
    p0 = s0[s0.primary].set_index("stadium_id")
    nb = summary[summary.primary & summary["shift"].isin([-1, 1])].median_rel_pct
    big = [sid for sid in ("GS", "FB", "BJK") if sid in p0.index]
    if big and set(big) <= clear:
        txt = ", ".join(f"{sid} %{tr(p0.at[sid, 'adj_rel_pct'], 0)}" for sid in big)
        L.append("- Büyük üç stadyumda maç günü stadyuma en yakın istasyonlara giren yolcu belirgin biçimde artıyor "
                 f"(komşu günlere göre medyan artış: {txt}); maçtan önceki ve sonraki günlerde böyle bir artış yok. "
                 "Taraftar talebinin bir kısmı raylı sistemle karşılanıyor. Yine de yol hızları bu stadyumlarda maç "
                 "sonrasında belirgin düşüyor (M1), yani raylı sistem talebin tamamını almıyor.")
    for sid, name in (("KAS", "Kasımpaşa"), ("IBFK", "Başakşehir")):
        if sid not in p0.index:
            continue
        r = p0.loc[sid]
        if sid in clear:
            L.append(f"- {name}: küçük ama komşu günlerden ayrışan bir artış var (ortalama {tr(r.mean_delta, 0)} "
                     f"fazladan giriş, komşu günlere göre %{tr(r.adj_rel_pct)}; {peq(r.adj_p_holm, 'Holm p')}). "
                     "Seyirci az olduğu için beklenen büyüklükte; yol trafiğinde etki görülmemişti.")
        else:
            L.append(f"- {name}: maç günündeki artış (%{tr(r.median_rel_pct)}) komşu günlerdeki kaymadan ayrışmıyor "
                     f"(komşu günlere göre %{tr(r.adj_rel_pct)}, {peq(r.adj_p_holm, 'Holm p')}). Yani maç etkisi "
                     "görünmüyor; yol trafiğinde de etki yoktu. Seyirci az ve istasyon zaten çok kalabalık.")
    if len(nb):
        L.append(f"- Maçtan bir gün önce ve sonra da küçük bir pozitif kayma var (ana gruplarda %{tr(nb.min())} ile "
                 f"%{tr(nb.max())} arası). Bu yüzden asıl karar komşu günlere göre testle veriliyor.")
    L.append("- Veri günlük: yolcunun maç öncesinde mi sonrasında mı geldiğini ayıramıyoruz. İBB'nin saatlik toplu "
             "taşıma veri seti hat düzeyinde ve aylık 1-1,8 GB; bu çalışmada kullanılmadı.")
    L.append("- Maç günü istasyon kapatma ya da ek sefer kararları için geçmişe dönük bir veri seti bulunamadı "
             "(Metro İstanbul duyuru servisi sadece güncel duyuruları veriyor). Bu yüzden ek seferin etkisi ayrı "
             "ölçülemedi.")
    L.append("- Bu ek bir mekanizma analizi; H1'in ana sonucunu değiştirmez.")
    out = REPORTS / "RAYLI_RAPORU.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    return out


# ---------------------------------------------------------------------------
def main():
    from model_h1 import read_optional
    print("Raylı sistem eki")
    r = load_rail()
    g = daily_groups(r)
    cov = coverage_table(r, g)
    print(f"  veri: {len(r):,} satır, {r.station_number.nunique()} istasyon, {r.date.min():%Y-%m-%d} - {r.date.max():%Y-%m-%d}")
    allm = load_matches()
    m = allm[(allm.fans_allowed == 1) & (allm.date >= g.index.min()) & (allm.date <= g.index.max())].copy()
    controls = pd.read_csv(INTERIM / "control_days.csv", dtype={"match_id": str})
    events = read_optional("events.csv")
    fb = uym_football_dates(allm)
    blackout = blackout_dates(events, allm, fb)
    e = match_effects(g, m, controls, blackout)
    rng = np.random.default_rng(SEED)
    summary = summarize(e, rng)
    att = attendance()
    share, per_match = rail_share(e, att)
    ttab = traffic_table(summary, share)

    # Sağlamlık: (a) konser günleri de kontrol olamaz, (b) medyan yerine ortalama, (c) sadece 2023-2025
    conc = concert_dates()
    rob_rows = []
    scen = {"Ana": (blackout, "median", m),
            "Konser günleri de çıkarıldı": (blackout | conc, "median", m),
            "Kontrol ortalaması (medyan yerine)": (blackout, "mean", m),
            "Sadece 2023 ve sonrası": (blackout, "median", m[m.date >= "2023-01-01"])}
    for name, (bo, stat, mm) in scen.items():
        ee = match_effects(g, mm, controls, bo, shifts=[0], stat=stat)
        ee = ee[ee.primary]
        for grp, d in ee.groupby("group"):
            rob_rows.append(dict(scenario=name, group=grp, label=GROUP_LABEL[grp], n_matches=len(d),
                                 mean_delta=d.delta.mean(), median_rel_pct=100 * np.expm1(np.median(d.log_ratio))))
    rob = pd.DataFrame(rob_rows)
    rob["order"] = rob.group.map({v: i for i, v in enumerate(PRIMARY.values())})
    rob = rob.sort_values(["order", "scenario"]).drop(columns="order")

    figs = make_figure(summary)
    info = dict(n_matches=int(e[e["shift"] == 0].match_id.nunique()), n_rows=len(r),
                first=f"{r.date.min():%Y-%m-%d}", last=f"{r.date.max():%Y-%m-%d}",
                n_blackout=len(blackout), n_uym_football=len(fb), n_concert_days=len(conc), seed=SEED,
                min_controls=MIN_CONTROLS)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    e.to_csv(PROCESSED / "rail_mac_etkileri.csv", index=False)
    summary.to_csv(PROCESSED / "rail_ozet.csv", index=False)
    share.to_csv(PROCESSED / "rail_seyirci_payi.csv", index=False)
    ttab.to_csv(PROCESSED / "rail_yol_ray.csv", index=False)
    rob.to_csv(PROCESSED / "rail_saglamlik.csv", index=False)
    cov.to_csv(PROCESSED / "rail_istasyonlar.csv", index=False)
    (PROCESSED / "rail_manifest.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    rep = write_report(cov, summary, share, ttab, rob, info, figs)

    s0 = summary[summary.primary & (summary["shift"] == 0)]
    print(f"  seyircili maç: {info['n_matches']}; kontrol dışı gün: {len(blackout)} (UYM futbol {len(fb)}, konser {len(conc)})")
    with pd.option_context("display.width", 160):
        print(ordered(s0)[["label", "n_matches", "mean_delta", "median_rel_pct", "p_holm", "adj_rel_pct", "adj_p_holm"]]
              .round(4).to_string(index=False))
        pl = summary[summary.primary & summary["shift"].isin([-1, 1])]
        print("  plasebo (bir gün önce / sonra), medyan artış %:")
        print(pl.pivot(index="label", columns="shift", values="median_rel_pct").round(1).to_string())
        print("  (adj_ = komşu günlere göre: maç günü - bir gün önce/sonra ortalaması)")
        if len(share):
            print(share[["stadium_id", "n_matches", "median_attendance", "median_share", "slope"]].round(3)
                  .to_string(index=False))
    print(f"Rapor: {rep.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
