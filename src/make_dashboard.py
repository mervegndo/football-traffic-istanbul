"""
make_dashboard.py - Etkileşimli sonuç gezgini (tek dosya HTML): reports/dashboard/index.html

Çalıştırma (model_h1.py ve model_extensions.py'den SONRA):
    python src/make_dashboard.py

Dosya internet bağlantısı gerektirmez (yazı tipleri hariç; yoksa sistem yazı tipine düşer). Tarayıcıda çift
tıklayıp açılır, sunumda canlı gösterilebilir. İçindeki sayılar CSV'lerden gömülür:
  - model_h1_stadium.csv      stadyum x pencere etkisi (M1)
  - model_h1_event_study.csv  stadyum x rel_hour etkisi (M1-ES)
  - ext_cell_effects.csv      hücre x pencere etkisi (E2d), koordinatlar
  - match_effects.csv         maç başına Faz 1 farkı (halka 0-1)
  - attendance.csv            seyirci (collect_attendance.py)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_dataset import INTERIM, PROCESSED, ROOT  # noqa: E402
from collect_attendance import club_key  # noqa: E402

OUT = ROOT / "reports" / "dashboard" / "index.html"
STADIUM_XY = {"FB": (40.98778, 29.03694), "BJK": (41.03917, 28.99417), "GS": (41.10278, 28.99056),
              "IBFK": (41.12278, 28.80861), "KAS": (41.03278, 28.97250)}
NAMES = {"FB": "Kadıköy", "BJK": "Beşiktaş", "GS": "Seyrantepe", "IBFK": "Başakşehir", "KAS": "Kasımpaşa"}
TEAMS = {"FB": "Fenerbahçe", "BJK": "Beşiktaş", "GS": "Galatasaray", "IBFK": "Başakşehir", "KAS": "Kasımpaşa"}


def r(v, nd=2):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), nd)


CLEAN = {"BASAKSEHIR": "Başakşehir", "ISTANBULSPOR": "İstanbulspor", "ADANA": "Adana Demirspor", "ALANYA": "Alanyaspor",
         "ALTAY": "Altay", "ANTALYA": "Antalyaspor", "KONYA": "Konyaspor", "HATAY": "Hatayspor", "KAYSERI": "Kayserispor",
         "BESIKTAS": "Beşiktaş", "GIRESUN": "Giresunspor", "ERZURUM": "Erzurumspor", "SIVAS": "Sivasspor",
         "KARAGUMRUK": "Fatih Karagümrük", "FENERBAHCE": "Fenerbahçe", "GALATASARAY": "Galatasaray",
         "GAZIANTEP": "Gaziantep FK", "GENCLERBIRLIGI": "Gençlerbirliği", "GOZTEPE": "Göztepe", "UMRANIYE": "Ümraniyespor",
         "MALATYA": "Yeni Malatyaspor", "KASIMPASA": "Kasımpaşa", "ANKARAGUCU": "Ankaragücü", "SAMSUN": "Samsunspor",
         "PENDIK": "Pendikspor", "BODRUM": "Bodrum FK", "TRABZON": "Trabzonspor", "DENIZLI": "Denizlispor",
         "RIZE": "Çaykur Rizespor", "EYUP": "Eyüpspor"}


def team(name: str) -> str:
    """TFF'deki sponsorlu adı (ör. 'BITEXEN ANTALYASPOR') sade kulüp adına çevirir."""
    return CLEAN.get(club_key(name), str(name).title())


def build_data() -> dict:
    st = pd.read_csv(PROCESSED / "model_h1_stadium.csv")
    es = pd.read_csv(PROCESSED / "model_h1_event_study.csv")
    pc = pd.read_csv(PROCESSED / "ext_cell_effects.csv")
    me = pd.read_csv(PROCESSED / "match_effects.csv", dtype={"match_id": str})
    att = pd.read_csv(INTERIM / "attendance.csv", dtype={"match_id": str})
    m = pd.read_csv(INTERIM / "matches.csv", dtype={"match_id": str})

    data = {"stadiums": {}}
    for s in STADIUMS:
        d = {"name": NAMES[s], "team": TEAMS[s], "lat": STADIUM_XY[s][0], "lon": STADIUM_XY[s][1]}
        q = st[st.stadium_id == s].set_index("window")
        d["windows"] = {w: {"e": r(q.loc[w, "effect_pct"]), "lo": r(q.loc[w, "effect_pct_low"]),
                            "hi": r(q.loc[w, "effect_pct_high"])} for w in ("pre", "during", "post")}
        d["n_matches"] = int(q.n_matches.iloc[0])
        e = es[es.stadium_id == s].sort_values("rel_hour")
        d["es"] = [[int(a), r(b), r(c), r(dd)] for a, b, c, dd in
                   zip(e.rel_hour, e.effect_pct, e.effect_pct_low, e.effect_pct_high)]
        cells = []
        for (g, ring), cg in pc[pc.stadium_id == s].groupby(["geohash", "ring"]):
            c0 = cg.iloc[0]
            cells.append({"g": g, "ring": int(ring), "lat": r(c0.lat, 5), "lon": r(c0.lon, 5),
                          "km": r(c0.dist_km, 2), "hw": int(c0.highway),
                          "w": {row.window: [r(row.effect_pct, 1), r(row.effect_pct_low, 1), r(row.effect_pct_high, 1)]
                                for row in cg.itertuples(index=False)}})
        d["cells"] = cells
        data["stadiums"][s] = d

    # Maçlar: Faz 1 maç başına fark (halka 0-1), H1 örneklemi
    w = me[(me.ring_group == "r01") & (me.eligible_h1 == 1)].pivot_table(
        index="match_id", columns="window", values="diff_pct").reset_index()
    w = w.merge(m[["match_id", "stadium_id", "kickoff_local", "home_team", "away_team", "home_goals", "away_goals",
                   "is_derby", "fans_allowed"]], on="match_id", how="left")
    w = w.merge(att[["match_id", "attendance", "attendance_source"]], on="match_id", how="left")
    rows = []
    for x in w.sort_values("kickoff_local").itertuples(index=False):
        rows.append({"s": x.stadium_id, "t": str(x.kickoff_local)[:16], "h": team(x.home_team), "a": team(x.away_team),
                     "sc": f"{int(x.home_goals)}–{int(x.away_goals)}", "d": int(x.is_derby), "f": int(x.fans_allowed),
                     "att": None if pd.isna(x.attendance) or x.attendance_source != "wikipedia" else int(x.attendance),
                     "pre": r(getattr(x, "pre", np.nan), 1), "dur": r(getattr(x, "during", np.nan), 1),
                     "post": r(getattr(x, "post", np.nan), 1)})
    data["matches"] = rows
    return data


STADIUMS = ("FB", "BJK", "GS", "IBFK", "KAS")


HTML = r"""<title>Maç Günü Trafiği</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap">
<style>
/* Layout: scoreboard header (stadium chips + window toggle), then a 2-column board: cell map | hourly curve,
   then crowd scatter and the match table. Data colors follow the report figures (blue = effect, orange = stadium). */
:root {
  --bg: #f6f7f9; --panel: #ffffff; --ink: #11161d; --ink2: #4f5864; --muted: #8a929c; --line: #e3e6ea;
  --accent: #0d5c63; --data: #2a78d6; --data-soft: rgba(42,120,214,.16); --mark: #eb6834; --pos: #d9dce1;
  --ramp0: #eef4fb; --ramp1: #0b3e7a;
  --f-display: "Barlow Condensed", "Arial Narrow", system-ui, sans-serif;
  --f-body: "Inter", system-ui, -apple-system, "Segoe UI", sans-serif;
  --f-mono: "JetBrains Mono", ui-monospace, "SFMono-Regular", Menlo, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #0f1318; --panel: #171c23; --ink: #eef1f4; --ink2: #b3bbc5; --muted: #7f8893; --line: #2a313a;
  --accent: #4fb3bb; --data: #3987e5; --data-soft: rgba(57,135,229,.22); --mark: #d95926; --pos: #3a424c;
  --ramp0: #1c2632; --ramp1: #7fb6f5; color-scheme: dark; } }
:root[data-theme="dark"] {
  --bg: #0f1318; --panel: #171c23; --ink: #eef1f4; --ink2: #b3bbc5; --muted: #7f8893; --line: #2a313a;
  --accent: #4fb3bb; --data: #3987e5; --data-soft: rgba(57,135,229,.22); --mark: #d95926; --pos: #3a424c;
  --ramp0: #1c2632; --ramp1: #7fb6f5; color-scheme: dark; }
* { box-sizing: border-box; }
body { background: var(--bg); color: var(--ink); font-family: var(--f-body); font-size: 14px; line-height: 1.5; }
.wrap { max-width: 1180px; margin: 0 auto; padding-block: 24px 48px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px));
  display: grid; gap: 20px; }
header { display: grid; gap: 14px; }
.eyebrow { font-family: var(--f-mono); font-size: 11px; letter-spacing: .08em; text-transform: uppercase; color: var(--accent); }
h1 { font-family: var(--f-display); font-weight: 700; font-size: clamp(32px, 5vw, 48px); line-height: 1; margin: 0; text-wrap: balance; }
.lede { color: var(--ink2); max-width: 68ch; margin: 0; }
.controls { display: flex; flex-wrap: wrap; gap: 12px 24px; align-items: center; }
.seg { display: flex; flex-wrap: wrap; gap: 6px; }
.seg button { font: 600 15px/1 var(--f-display); letter-spacing: .02em; padding: 8px 12px; border-radius: 6px;
  border: 1px solid var(--line); background: var(--panel); color: var(--ink2); cursor: pointer; }
.seg button[aria-pressed="true"] { background: var(--ink); color: var(--bg); border-color: var(--ink); }
.seg button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.label { font-family: var(--f-mono); font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .06em; }
.score { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1px; background: var(--line);
  border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
.score > div { background: var(--panel); padding: 12px 14px; display: grid; gap: 2px; cursor: pointer; }
.score > div.on { box-shadow: inset 0 -3px 0 var(--data); }
.score .v { font-family: var(--f-display); font-size: 34px; font-weight: 600; font-variant-numeric: tabular-nums; line-height: 1.05; }
.score .ci { font-family: var(--f-mono); font-size: 11px; color: var(--muted); font-variant-numeric: tabular-nums; }
.board { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr); gap: 20px; }
.panel { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 16px; display: grid; gap: 10px; min-width: 0; }
.panel h2 { font-family: var(--f-display); font-weight: 600; font-size: 20px; margin: 0; }
.panel p.note { margin: 0; color: var(--ink2); font-size: 13px; }
svg { display: block; width: 100%; height: auto; overflow: visible; }
svg text { fill: var(--ink2); font-family: var(--f-mono); font-size: 10px; }
.legend { display: flex; gap: 14px; flex-wrap: wrap; align-items: center; font-size: 12px; color: var(--ink2); }
.ramp { width: 120px; height: 10px; border-radius: 2px; background: linear-gradient(90deg, var(--ramp0), var(--ramp1)); }
.sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; vertical-align: -1px; margin-right: 4px; }
.tip { position: fixed; pointer-events: none; background: var(--ink); color: var(--bg); padding: 8px 10px; border-radius: 6px;
  font-size: 12px; line-height: 1.4; max-width: 260px; z-index: 20; }
.tip b { font-weight: 600; }
.tablewrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--line); white-space: nowrap; }
th { font-family: var(--f-mono); font-size: 11px; font-weight: 500; color: var(--muted); text-transform: uppercase; letter-spacing: .05em; cursor: pointer; }
td.n { font-family: var(--f-mono); font-variant-numeric: tabular-nums; text-align: right; }
th.n { text-align: right; }
.pill { font-family: var(--f-mono); font-size: 10px; padding: 1px 6px; border-radius: 99px; border: 1px solid var(--line); color: var(--ink2); margin-left: 6px; }
footer { color: var(--muted); font-size: 12px; max-width: 80ch; }
@media (max-width: 820px) { .board { grid-template-columns: minmax(0, 1fr); } .score .v { font-size: 26px; } }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>

<div class="wrap">
  <header>
    <div class="eyebrow">İBB saatlik hız verisi · Süper Lig 2020–2025 · 5 stadyum</div>
    <h1>Maç günü, stadyum çevresinde trafik ne kadar yavaşlıyor?</h1>
    <p class="lede">Her maç günü, aynı hücre ve aynı saatte, aynı hafta gününe denk gelen 1–4 hafta önceki ve sonraki
      günlerle karşılaştırıldı (sabit etkili regresyon, hava, tatil ve Ramazan düzeltmeli). Bir stadyum ve pencere seçin.</p>
    <div class="controls">
      <div class="seg" id="stadiums" role="group" aria-label="Stadyum"></div>
    </div>
    <div class="score" id="score"></div>
  </header>

  <div class="board">
    <section class="panel">
      <h2 id="mapTitle">Hücre haritası</h2>
      <p class="note">Her kare yaklaşık 0,9 × 0,6 km'lik bir geohash hücresi. Renk, seçili pencerede o hücrenin hız düşüşü.</p>
      <svg id="map" viewBox="0 0 420 300" role="img" aria-label="Hücre haritası"></svg>
      <div class="legend"><span>0 %</span><span class="ramp"></span><span>−30 % ve üstü</span>
        <span><span class="sw" style="background: var(--pos)"></span>artış / fark yok</span>
        <span>▨ otoyol hücresi</span><span style="color: var(--mark)">★ stadyum</span></div>
    </section>
    <section class="panel">
      <h2>Saat saat etki</h2>
      <p class="note">Başlama saatine göre (0 = başlama saatini içeren saat). Bant %95 güven aralığı.</p>
      <svg id="es" viewBox="0 0 560 300" role="img" aria-label="Saat saat etki eğrisi"></svg>
    </section>
  </div>

  <section class="panel">
    <h2>Seyirci arttıkça etki büyüyor mu?</h2>
    <p class="note" id="attNote">Her nokta bir maç: maç sonrası (+2..+3) halka 0–1 hız farkı ve Wikipedia'daki seyirci sayısı.</p>
    <svg id="att" viewBox="0 0 900 260" role="img" aria-label="Seyirci ve maç sonrası etki"></svg>
  </section>

  <section class="panel">
    <h2>Maçlar</h2>
    <p class="note">Seçili stadyumun H1 örneklemindeki maçları. Fark: maç günü hızı ile kontrol günleri medyanı arasındaki % fark (halka 0–1). Başlığa tıklayıp sıralayın.</p>
    <div class="tablewrap"><table id="tbl"></table></div>
    <div class="seg"><button type="button" id="more"></button></div>
  </section>

  <footer>Kaynak: İBB Açık Veri (saatlik trafik yoğunluğu), TFF fikstürü, Open-Meteo, Wikipedia (seyirci). Kod: <span style="font-family: var(--f-mono)">src/make_dashboard.py</span>.
    Etkiler gözlemsel bir çalışmadan gelir; 2020–21 sezonu seyircisiz ve pandemi kısıtlamalı.</footer>
</div>
<div class="tip" id="tip" hidden></div>

<script>
const DATA = __DATA__;
const WIN = {pre: "Maç öncesi · −3..−1 saat", during: "Maç sırası · 0..+1", post: "Maç sonrası · +2..+3"};
const ORDER = ["FB", "BJK", "GS", "IBFK", "KAS"];
let state = {s: "FB", w: "post", sort: "post", asc: true, all: false};
try { const saved = JSON.parse(localStorage.getItem("mgt") || "{}"); if (saved.s) state.s = saved.s; if (saved.w) state.w = saved.w; } catch (e) {}
const fmt = (v, nd = 1) => v == null ? "–" : (v > 0 ? "+" : "") + v.toFixed(nd).replace(".", ",");
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const tip = document.getElementById("tip");
function showTip(ev, html) { tip.innerHTML = html; tip.hidden = false;
  const x = Math.min(ev.clientX + 14, window.innerWidth - 270); tip.style.left = x + "px"; tip.style.top = (ev.clientY + 14) + "px"; }
function hideTip() { tip.hidden = true; }
function mix(a, b, t) { const p = h => [1,3,5].map(i => parseInt(h.slice(i, i+2), 16));
  const A = p(a), B = p(b); return "rgb(" + A.map((v, i) => Math.round(v + (B[i] - v) * t)).join(",") + ")"; }

function save() { try { localStorage.setItem("mgt", JSON.stringify({s: state.s, w: state.w})); } catch (e) {} }

function renderChips() {
  const box = document.getElementById("stadiums"); box.innerHTML = "";
  ORDER.forEach(s => { const b = document.createElement("button"); b.type = "button"; b.id = "st-" + s;
    b.textContent = DATA.stadiums[s].name + " · " + DATA.stadiums[s].team; b.setAttribute("aria-pressed", s === state.s);
    b.onclick = () => { state.s = s; save(); render(); }; box.appendChild(b); });
}
function renderScore() {
  const d = DATA.stadiums[state.s], box = document.getElementById("score"); box.innerHTML = "";
  ["pre", "during", "post"].forEach(w => { const v = d.windows[w]; const el = document.createElement("div");
    el.className = w === state.w ? "on" : ""; el.tabIndex = 0; el.setAttribute("role", "button");
    el.innerHTML = `<span class="label">${WIN[w]}</span><span class="v">${fmt(v.e)} %</span><span class="ci">%95 GA ${fmt(v.lo)} … ${fmt(v.hi)} · ${d.n_matches} maç</span>`;
    el.onclick = () => { state.w = w; save(); render(); };
    el.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); el.click(); } };
    box.appendChild(el); });
}
function renderMap() {
  const d = DATA.stadiums[state.s], svg = document.getElementById("map"); svg.innerHTML = "";
  document.getElementById("mapTitle").textContent = "Hücre haritası · " + WIN[state.w].split(" · ")[0];
  const lats = d.cells.map(c => c.lat), lons = d.cells.map(c => c.lon);
  const dlon = 0.010986, dlat = 0.005493, k = Math.cos(41 * Math.PI / 180);
  const minLon = Math.min(...lons) - dlon/2, maxLon = Math.max(...lons) + dlon/2, minLat = Math.min(...lats) - dlat/2, maxLat = Math.max(...lats) + dlat/2;
  const W = 420, H = 300, pad = 10, sx = (W - 2*pad) / ((maxLon - minLon) * k), sy = (H - 2*pad) / (maxLat - minLat), s = Math.min(sx, sy);
  const ox = (W - (maxLon - minLon) * k * s) / 2, oy = (H - (maxLat - minLat) * s) / 2;
  const X = lon => ox + (lon - minLon) * k * s, Y = lat => oy + (maxLat - lat) * s;
  const r0 = css("--ramp0"), r1 = css("--ramp1"), pos = css("--pos"), panel = css("--panel");
  const ns = "http://www.w3.org/2000/svg";
  const defs = document.createElementNS(ns, "defs");
  defs.innerHTML = `<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="${panel}" stroke-width="1.6" opacity=".75"/></pattern>`;
  svg.appendChild(defs);
  d.cells.forEach(c => { const v = c.w[state.w]; if (!v) return; const e = v[0];
    const fill = e >= 0 ? pos : mix(r0, r1, Math.min(-e, 30) / 30);
    const x = X(c.lon - dlon/2), y = Y(c.lat + dlat/2), w = dlon * k * s, h = dlat * s;
    const g = document.createElementNS(ns, "g");
    g.innerHTML = `<rect x="${x+1}" y="${y+1}" width="${w-2}" height="${h-2}" rx="3" fill="${fill}"/>` +
      (c.hw ? `<rect x="${x+1}" y="${y+1}" width="${w-2}" height="${h-2}" rx="3" fill="url(#hatch)"/>` : "");
    g.style.cursor = "default";
    g.addEventListener("mousemove", ev => showTip(ev, `<b>${c.g}</b> · halka ${c.ring} · ${String(c.km).replace(".", ",")} km${c.hw ? " · otoyol" : ""}<br>${WIN[state.w].split(" · ")[0]}: <b>${fmt(e)} %</b><br>%95 GA ${fmt(v[1])} … ${fmt(v[2])}`));
    g.addEventListener("mouseleave", hideTip); svg.appendChild(g); });
  const st = document.createElementNS(ns, "text"); st.setAttribute("x", X(d.lon)); st.setAttribute("y", Y(d.lat) + 6);
  st.setAttribute("text-anchor", "middle"); st.setAttribute("style", `fill:${css("--mark")};font-size:20px;font-family:system-ui`); st.textContent = "★";
  svg.appendChild(st);
}
function renderES() {
  const d = DATA.stadiums[state.s], svg = document.getElementById("es"), ns = "http://www.w3.org/2000/svg"; svg.innerHTML = "";
  const W = 560, H = 300, L = 44, R = 12, T = 18, B = 34;
  const vals = d.es.flatMap(r => [r[2], r[3]]); let lo = Math.min(-5, ...vals), hi = Math.max(3, ...vals);
  lo = Math.floor(lo / 5) * 5; hi = Math.ceil(hi / 5) * 5;
  const X = h => L + (h + 6) / 12 * (W - L - R), Y = v => T + (hi - v) / (hi - lo) * (H - T - B);
  let s = "";
  const win = {pre: [-3, -1], during: [0, 1], post: [2, 3]}[state.w];
  s += `<rect x="${X(win[0]-.5)}" y="${T}" width="${X(win[1]+.5)-X(win[0]-.5)}" height="${H-T-B}" fill="var(--data-soft)" opacity=".5"/>`;
  for (let v = lo; v <= hi; v += 5) s += `<line x1="${L}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)" stroke-width="${v===0?1.4:1}" ${v===0?'stroke-dasharray="4 3"':''}/><text x="${L-6}" y="${Y(v)+3}" text-anchor="end">${v}%</text>`;
  for (let h = -6; h <= 6; h++) s += `<text x="${X(h)}" y="${H-B+16}" text-anchor="middle">${h>0?"+"+h:h}</text>`;
  s += `<text x="${(L+W-R)/2}" y="${H-4}" text-anchor="middle">başlamaya göre saat</text>`;
  const band = d.es.map(r => `${X(r[0])},${Y(r[3])}`).join(" ") + " " + d.es.slice().reverse().map(r => `${X(r[0])},${Y(r[2])}`).join(" ");
  s += `<polygon points="${band}" fill="var(--data-soft)"/>`;
  s += `<polyline points="${d.es.map(r => `${X(r[0])},${Y(r[1])}`).join(" ")}" fill="none" stroke="var(--data)" stroke-width="2"/>`;
  d.es.forEach(r => { s += `<circle cx="${X(r[0])}" cy="${Y(r[1])}" r="4.5" fill="var(--data)" stroke="var(--panel)" stroke-width="2"/>`; });
  s += `<line id="cross" x1="0" x2="0" y1="${T}" y2="${H-B}" stroke="var(--ink2)" stroke-width="1" opacity="0"/>`;
  s += `<rect id="hit" x="${L}" y="${T}" width="${W-L-R}" height="${H-T-B}" fill="transparent"/>`;
  svg.innerHTML = s;
  const hit = svg.querySelector("#hit"), cross = svg.querySelector("#cross");
  hit.addEventListener("mousemove", ev => { const pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
    const p = pt.matrixTransform(svg.getScreenCTM().inverse()); const h = Math.max(-6, Math.min(6, Math.round((p.x - L) / (W-L-R) * 12 - 6)));
    const r = d.es.find(z => z[0] === h); if (!r) return; cross.setAttribute("x1", X(h)); cross.setAttribute("x2", X(h)); cross.setAttribute("opacity", .6);
    showTip(ev, `<b>${h > 0 ? "+" + h : h}. saat</b> · ${d.name}<br>Etki: <b>${fmt(r[1])} %</b><br>%95 GA ${fmt(r[2])} … ${fmt(r[3])}`); });
  hit.addEventListener("mouseleave", () => { cross.setAttribute("opacity", 0); hideTip(); });
}
function renderAtt() {
  const svg = document.getElementById("att"); svg.innerHTML = "";
  const rows = DATA.matches.filter(m => m.s === state.s && m.att != null && m.f === 1 && m.post != null);
  const all = DATA.matches.filter(m => m.att != null && m.f === 1 && m.post != null);
  document.getElementById("attNote").textContent = `Her nokta bir maç (${rows.length} maç, ${DATA.stadiums[state.s].name}; gri noktalar diğer stadyumlar): maç sonrası (+2..+3) halka 0–1 hız farkı ve Wikipedia'daki seyirci sayısı.`;
  const W = 900, H = 260, L = 44, R = 12, T = 12, B = 34;
  const maxA = Math.ceil(Math.max(...all.map(m => m.att)) / 10000) * 10000;
  const ys = all.map(m => m.post); let lo = Math.floor(Math.min(...ys) / 10) * 10, hi = Math.max(10, Math.ceil(Math.max(...ys) / 10) * 10);
  const X = a => L + a / maxA * (W - L - R), Y = v => T + (hi - v) / (hi - lo) * (H - T - B);
  let s = "";
  for (let v = lo; v <= hi; v += 10) s += `<line x1="${L}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)" ${v===0?'stroke-dasharray="4 3" stroke-width="1.4"':''}/><text x="${L-6}" y="${Y(v)+3}" text-anchor="end">${v}%</text>`;
  for (let a = 0; a <= maxA; a += 10000) s += `<text x="${X(a)}" y="${H-B+16}" text-anchor="middle">${a/1000} bin</text>`;
  s += `<text x="${(L+W-R)/2}" y="${H-4}" text-anchor="middle">seyirci</text>`;
  all.filter(m => m.s !== state.s).forEach(m => { s += `<circle cx="${X(m.att)}" cy="${Y(m.post)}" r="3" fill="var(--muted)" opacity=".35"/>`; });
  svg.innerHTML = s;
  const ns = "http://www.w3.org/2000/svg";
  rows.forEach(m => { const c = document.createElementNS(ns, "circle"); c.setAttribute("cx", X(m.att)); c.setAttribute("cy", Y(m.post)); c.setAttribute("r", 5);
    c.setAttribute("fill", "var(--data)"); c.setAttribute("stroke", "var(--panel)"); c.setAttribute("stroke-width", 2);
    c.addEventListener("mousemove", ev => showTip(ev, `<b>${m.h} ${m.sc} ${m.a}</b><br>${m.t.replace("T", " ")}${m.d ? " · derbi" : ""}<br>Seyirci: ${m.att.toLocaleString("tr-TR")}<br>Maç sonrası: <b>${fmt(m.post)} %</b>`));
    c.addEventListener("mouseleave", hideTip); svg.appendChild(c); });
}
function renderTable() {
  const rows = DATA.matches.filter(m => m.s === state.s).slice();
  const k = state.sort; rows.sort((a, b) => { const x = a[k], y = b[k]; if (x == null) return 1; if (y == null) return -1;
    return (x < y ? -1 : x > y ? 1 : 0) * (state.asc ? 1 : -1); });
  const cols = [["t", "Tarih", 0], ["h", "Maç", 0], ["att", "Seyirci", 1], ["pre", "Öncesi %", 1], ["dur", "Sırası %", 1], ["post", "Sonrası %", 1]];
  let h = "<thead><tr>" + cols.map(([c, n, num]) => `<th class="${num ? "n" : ""}" data-k="${c}" scope="col">${n}${state.sort === c ? (state.asc ? " ↑" : " ↓") : ""}</th>`).join("") + "</tr></thead><tbody>";
  const shown = state.all ? rows : rows.slice(0, 12);
  shown.forEach(m => { h += `<tr><td>${m.t.slice(0, 10)}</td><td>${m.h} ${m.sc} ${m.a}${m.d ? '<span class="pill">derbi</span>' : ""}${m.f ? "" : '<span class="pill">seyircisiz</span>'}</td>` +
    `<td class="n">${m.att == null ? "–" : m.att.toLocaleString("tr-TR")}</td><td class="n">${fmt(m.pre)}</td><td class="n">${fmt(m.dur)}</td><td class="n">${fmt(m.post)}</td></tr>`; });
  const t = document.getElementById("tbl"); t.innerHTML = h + "</tbody>";
  const more = document.getElementById("more"); more.hidden = rows.length <= 12;
  more.textContent = state.all ? "İlk 12 maçı göster" : `Tüm ${rows.length} maçı göster`;
  more.onclick = () => { state.all = !state.all; renderTable(); };
  t.querySelectorAll("th").forEach(th => th.onclick = () => { const c = th.dataset.k; state.asc = state.sort === c ? !state.asc : true; state.sort = c; renderTable(); });
}
function render() { renderChips(); renderScore(); renderMap(); renderES(); renderAtt(); renderTable(); }
render();
window.matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", render);
new MutationObserver(render).observe(document.documentElement, {attributes: true, attributeFilter: ["data-theme"]});
</script>
"""


def main():
    data = build_data()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    body = HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    # Tarayıcıda doğrudan açılabilmesi için tam belge (artifact yayınında iskelet zaten ekleniyor)
    doc = "<!doctype html>\n<html lang=\"tr\">\n<head>\n<meta charset=\"utf-8\">\n" \
          "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n" + body.replace(
              "<div class=\"wrap\">", "</head>\n<body>\n<div class=\"wrap\">", 1) + "\n</body>\n</html>\n"
    OUT.write_text(doc, encoding="utf-8")
    (OUT.parent / "artifact.html").write_text(body, encoding="utf-8")
    print(f"Yazıldı: {OUT} ({OUT.stat().st_size / 1024:.0f} KB). Tarayıcıda açın.")


if __name__ == "__main__":
    main()
