/* TradeBot Backtester — Graf so sviečkami na TradingView Lightweight Charts. */
"use strict";

// --------------------------------------------------------------------------- //
// Graf so sviečkami (detail behu, karta Live, Diverzifikácia → Živé behy)
//
// - Knižnica je TradingView Lightweight Charts v5 (Apache 2.0) v static/vendor/, bez CDN.
// - Graf kreslí, posúva a zoomuje ako TradingView: koliesko zoomuje, ťah posúva, ťah osi mení mierku.
// - Os x je v indexoch barov, takže medzery (víkend, noc) graf zhustí ako TradingView.
// - Kresby (pásy, boxy, čiary, štítky, značky) kreslí vlastný plugin `TvShapes` priamo na plátno.
// - Časy prichádzajú v ms UTC a graf ich ukazuje v UTC.
// - Tlačidlo ⛶ dá na celú obrazovku prvok `fullscreen` (panel s nástrojmi aj grafom), Esc ho vráti.
// --------------------------------------------------------------------------- //

const TV_HANDLES = new Set();
const TV_DASH = { dot: [2, 3], dash: [6, 4] };

function tvCssVar(name, fallback) {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v || fallback;
}

function tvOptions() {
  const dark = isDarkTheme(), line = tvCssVar("--line", dark ? "#2b3a43" : "#dce6ea");
  const grid = dark ? "rgba(144,164,173,0.12)" : "rgba(42,46,57,0.07)";
  return {
    autoSize: true,
    layout: { background: { type: "solid", color: tvCssVar("--card", dark ? "#17222b" : "#fff") },
      textColor: tvCssVar("--ink", dark ? "#e6edf0" : "#142c36"), fontSize: 11, attributionLogo: true },
    grid: { vertLines: { color: grid }, horzLines: { color: grid } },
    rightPriceScale: { borderColor: line, scaleMargins: { top: 0.08, bottom: 0.08 } },
    timeScale: { borderColor: line, timeVisible: true, secondsVisible: false, rightOffset: 5 },
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
  };
}

/** Počet desatinných miest cien (max. 6), aby os ukázala EURUSD aj BTC správne. */
function tvPrecision(values) {
  let p = 2;
  for (let i = 0; i < values.length && i < 400; i++) {
    const s = String(values[i]), d = s.indexOf(".");
    if (d >= 0) p = Math.max(p, Math.min(6, s.length - d - 1));
  }
  return p;
}

/**
 * Graf v prvku `el` (prvok musí mať výšku). Druhé volanie na ten istý prvok vráti ten istý graf.
 * `opts.fullscreen` je prvok pre celú obrazovku (predvolene `el`), `opts.title` je názov v legende.
 */
function tvChart(el, opts = {}) {
  if (el._tv && el._tv.el === el) { if (opts.title !== undefined) el._tv.title = opts.title; return el._tv; }
  for (const old of TV_HANDLES) if (!old.el.isConnected) { old.chart.remove(); TV_HANDLES.delete(old); }
  el.innerHTML = "";
  if (getComputedStyle(el).position === "static") el.style.position = "relative";
  const chart = LightweightCharts.createChart(el, tvOptions());
  const candles = chart.addSeries(LightweightCharts.CandlestickSeries, {
    upColor: GREEN, downColor: RED, borderUpColor: GREEN, borderDownColor: RED, wickUpColor: GREEN, wickDownColor: RED,
    priceLineVisible: false });
  const volume = chart.addSeries(LightweightCharts.HistogramSeries, {
    priceScaleId: "vol", priceFormat: { type: "volume" }, lastValueVisible: false, priceLineVisible: false });
  chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
  const h = { el, chart, candles, volume, title: opts.title || "", T: [], bars: [], step: 60e3, quiet: 0, rangeCb: null,
    shapes: [], prim: null, hover: null };
  h.prim = new TvShapes(h);
  candles.attachPrimitive(h.prim);

  const mk = (cls, html = "") => { const d = document.createElement("div"); d.className = cls; d.innerHTML = html; el.append(d); return d; };
  h.legend = mk("tv-legend");
  h.tip = mk("tv-tip"); h.tip.hidden = true;
  h.msg = mk("tv-msg"); h.msg.hidden = true;
  const fsTarget = opts.fullscreen || el;
  const fs = mk("tv-fs");
  fs.innerHTML = `<button type="button" class="ghost small" title="celá obrazovka (Esc vráti)">⛶</button>`;
  // Keď prehliadač celú obrazovku odmietne alebo ju do 1 s nezačne (vložený prehliadač, iframe),
  // panel vyplní celé okno.
  fs.firstChild.onclick = () => {
    if (document.fullscreenElement === fsTarget) { document.exitFullscreen(); return; }
    if (fsTarget.classList.contains("tv-max")) { fsTarget.classList.remove("tv-max"); return; }
    const maximize = () => { if (document.fullscreenElement !== fsTarget) fsTarget.classList.add("tv-max"); };
    if (!fsTarget.requestFullscreen) { maximize(); return; }
    fsTarget.requestFullscreen().catch(maximize);
    setTimeout(maximize, 1000);
  };
  if (!TV_HANDLES.size) {
    document.addEventListener("keydown", e => { if (e.key === "Escape") for (const x of $$(".tv-max")) x.classList.remove("tv-max"); });
  }

  // `rangeCb` dostane len posun a zoom od používateľa (myš, koliesko, dotyk, klávesy). Zmeny
  // rozsahu, ktoré robí knižnica sama (okraj dát, zmena veľkosti), okno behu nemenia.
  h.userAt = 0;
  const touch = () => { h.userAt = Date.now(); };
  el.addEventListener("pointerdown", touch, true);
  el.addEventListener("pointermove", e => { if (e.buttons) touch(); }, true);
  for (const ev of ["wheel", "touchmove", "keydown", "dblclick"]) el.addEventListener(ev, touch, { capture: true, passive: true });
  chart.timeScale().subscribeVisibleLogicalRangeChange(r => {
    if (!r || !h.T.length || Date.now() < h.quiet || Date.now() - h.userAt > 1000 || !h.rangeCb) return;
    h.rangeCb(tvLogicalToTime(h, r.from), tvLogicalToTime(h, r.to));
  });
  chart.subscribeCrosshairMove(p => tvHover(h, p));
  el._tv = h;
  TV_HANDLES.add(h);
  return h;
}

/**
 * Sviečky: `[{t, o, h, l, c, v?, hc?, uc?, dc?}]`, `t` v ms UTC a vzostupne.
 * - `hc` je farba obrysu dutej sviečky.
 * - `uc` a `dc` sú vlastné farby rastúcej a klesajúcej sviečky.
 * - `withVolume` zapne stĺpce objemu pod sviečkami.
 */
function tvSetBars(h, bars, withVolume = false) {
  h.chart.applyOptions(tvOptions());
  const uniq = [];
  for (const b of bars) {
    if (uniq.length && uniq[uniq.length - 1].t >= b.t) { if (uniq[uniq.length - 1].t === b.t) uniq[uniq.length - 1] = b; continue; }
    uniq.push(b);
  }
  h.bars = uniq; h.T = uniq.map(b => b.t);
  const d = [];
  for (let i = 1; i < h.T.length; i++) d.push(h.T[i] - h.T[i - 1]);
  d.sort((a, b) => a - b);
  h.step = d.length ? d[d.length >> 1] : 60e3;
  const prec = tvPrecision(uniq.map(b => b.c));
  h.candles.applyOptions({ priceFormat: { type: "price", precision: prec, minMove: Math.pow(10, -prec) } });
  h.prec = prec;
  h.quiet = Date.now() + 400;
  h.candles.setData(uniq.map(b => {
    const x = { time: Math.floor(b.t / 1000), open: b.o, high: b.h, low: b.l, close: b.c };
    if (b.hc) { x.color = "rgba(0,0,0,0)"; x.borderColor = b.hc; x.wickColor = b.hc; }
    else if (b.uc) { const col = b.c >= b.o ? b.uc : b.dc; x.color = col; x.borderColor = col; x.wickColor = col; }
    return x;
  }));
  const up = "rgba(8,153,129,0.45)", down = "rgba(242,54,69,0.45)";
  h.volume.setData(withVolume ? uniq.filter(b => b.v != null).map(b => ({ time: Math.floor(b.t / 1000), value: b.v, color: b.c >= b.o ? up : down })) : []);
  h.msg.hidden = !!uniq.length;
  tvLegend(h, null);
}

/** Kresby nad a pod sviečkami (formát v `tvDraw`); `tip` je HTML do bubliny pri myši. */
function tvSetShapes(h, shapes) { h.shapes = shapes; h.prim.update(); }

/** Ukáže okno [from, to] v ms (programovo — `rangeCb` sa nezavolá). */
function tvSetVisible(h, from, to) {
  if (!h.T.length || !(to > from)) return;
  h.quiet = Date.now() + 400;
  h.chart.timeScale().setVisibleLogicalRange({ from: tvTimeToLogical(h, from), to: tvTimeToLogical(h, to) });
}

/** Text cez graf (chyba, žiadne dáta); prázdny text ho skryje. */
function tvMessage(h, text) { h.msg.textContent = text || ""; h.msg.hidden = !text; }

/** Prekreslí farby všetkých grafov po zmene témy. */
function tvRetheme() { for (const h of TV_HANDLES) if (h.el.isConnected) h.chart.applyOptions(tvOptions()); }

/** Čas (ms) → index baru aj medzi barmi a mimo dát (krokom typického baru). */
function tvTimeToLogical(h, ms) {
  const T = h.T, n = T.length;
  if (!n) return 0;
  if (ms <= T[0]) return (ms - T[0]) / h.step;
  if (ms >= T[n - 1]) return n - 1 + (ms - T[n - 1]) / h.step;
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (T[m] <= ms) lo = m; else hi = m; }
  return lo + (ms - T[lo]) / (T[hi] - T[lo]);
}

function tvLogicalToTime(h, x) {
  const T = h.T, n = T.length;
  if (!n) return 0;
  if (x <= 0) return T[0] + x * h.step;
  if (x >= n - 1) return T[n - 1] + (x - n + 1) * h.step;
  const i = Math.floor(x);
  return T[i] + (x - i) * (T[i + 1] - T[i]);
}

// --------------------------------------------------------------------------- //
// Kresby: plugin série sviečok (series primitive) s dvoma vrstvami
//
// Tvary (časy v ms UTC):
// - {t:"bg", x1, x2, c} je pás cez celú výšku.
// - {t:"box", x1, x2, y1, y2, fc, bc, dash, w} je obdĺžnik.
// - {t:"line", x1, y1, x2, y2, c, dash, w} je úsečka.
// - {t:"vline", x, c, w, tx} je zvislá čiara s textom hore.
// - {t:"label", x, y, tx, c, ab, tri} je text nad (`ab`) alebo pod bodom, `tri` pridá trojuholník.
// - {t:"mark", x, y, sym, c, size, open, ring} je značka: up, down, x, diamond, tick.
// - `top: true` dá tvar nad sviečky; bez neho idú pásy, boxy a čiary pod sviečky.
// --------------------------------------------------------------------------- //

class TvShapes {
  constructor(h) { this.h = h; this.req = null; this.views = [new TvShapesView(this, "bottom"), new TvShapesView(this, "top")]; }
  attached(p) { this.req = p.requestUpdate; }
  detached() { this.req = null; }
  updateAllViews() { /* súradnice sa počítajú až pri kreslení */ }
  paneViews() { return this.views; }
  update() { if (this.req) this.req(); }
}

class TvShapesView {
  constructor(p, z) { this.p = p; this.z = z; }
  zOrder() { return this.z; }
  renderer() { return { draw: target => target.useMediaCoordinateSpace(s => tvDraw(this.p.h, s.context, s.mediaSize, this.z === "top")) }; }
}

function tvIsTop(s) { return s.top || s.t === "label" || s.t === "mark" || s.t === "vline"; }

/** Čas (ms) → x v pixeloch. Knižnica prevádza len celé indexy barov, tak sa medzi nimi interpoluje. */
function tvX(h, ms) {
  const ts = h.chart.timeScale(), l = tvTimeToLogical(h, ms), i = Math.floor(l), f = l - i;
  const a = ts.logicalToCoordinate(i);
  if (a == null || !f) return a;
  const b = ts.logicalToCoordinate(i + 1);
  return b == null ? a : a + f * (b - a);
}
function tvY(h, p) { return h.candles.priceToCoordinate(p); }

function tvDraw(h, ctx, size, top) {
  if (!h.T.length) return;
  const W = size.width, H = size.height;
  for (const s of h.shapes) {
    if (tvIsTop(s) !== top) continue;
    ctx.setLineDash(TV_DASH[s.dash] || []);
    if (s.t === "bg") {
      const a = tvX(h, s.x1), b = tvX(h, s.x2);
      if (a == null || b == null || b < 0 || a > W) continue;
      ctx.fillStyle = s.c; ctx.fillRect(a, 0, b - a, H);
    } else if (s.t === "box") {
      const a = tvX(h, s.x1), b = tvX(h, s.x2), y1 = tvY(h, s.y1), y2 = tvY(h, s.y2);
      if (a == null || b == null || y1 == null || y2 == null || b < 0 || a > W) continue;
      const x = Math.min(a, b), y = Math.min(y1, y2), w = Math.abs(b - a), hh = Math.abs(y2 - y1);
      if (s.fc) { ctx.fillStyle = s.fc; ctx.fillRect(x, y, w, hh); }
      if (s.bc && (s.w ?? 1) > 0) { ctx.strokeStyle = s.bc; ctx.lineWidth = s.w ?? 1; ctx.strokeRect(x, y, w, hh); }
    } else if (s.t === "line") {
      const a = tvX(h, s.x1), b = tvX(h, s.x2), y1 = tvY(h, s.y1), y2 = tvY(h, s.y2);
      if (a == null || b == null || y1 == null || y2 == null || Math.max(a, b) < 0 || Math.min(a, b) > W) continue;
      ctx.strokeStyle = s.c; ctx.lineWidth = s.w ?? 1;
      ctx.beginPath(); ctx.moveTo(a, y1); ctx.lineTo(b, y2); ctx.stroke();
    } else if (s.t === "vline") {
      const a = tvX(h, s.x);
      if (a == null || a < 0 || a > W) continue;
      ctx.strokeStyle = s.c; ctx.lineWidth = s.w ?? 1;
      ctx.beginPath(); ctx.moveTo(a, 0); ctx.lineTo(a, H); ctx.stroke();
      if (s.tx) { ctx.font = "11px sans-serif"; ctx.fillStyle = s.c; ctx.textAlign = "center"; ctx.textBaseline = "top"; ctx.fillText(s.tx, a, 24); }
    } else if (s.t === "label") {
      const a = tvX(h, s.x), y = tvY(h, s.y);
      if (a == null || y == null || a < -100 || a > W + 100) continue;
      let yy = y;
      if (s.tri) { tvSymbol(ctx, a, s.ab ? y - 6 : y + 6, s.ab ? "down" : "up", 8, s.c, false, null); yy = s.ab ? y - 11 : y + 11; }
      const lines = String(s.tx || "").split("\n").filter(Boolean);
      ctx.font = "10px sans-serif"; ctx.fillStyle = s.c; ctx.textAlign = "center";
      ctx.textBaseline = s.ab ? "bottom" : "top";
      lines.forEach((ln, i) => ctx.fillText(ln, a, s.ab ? yy - 2 - (lines.length - 1 - i) * 11 : yy + 2 + i * 11));
    } else if (s.t === "mark") {
      const a = tvX(h, s.x), y = tvY(h, s.y);
      if (a == null || y == null || a < -20 || a > W + 20) continue;
      tvSymbol(ctx, a, y, s.sym, s.size || 10, s.c, !!s.open, s.ring || null);
    }
  }
  ctx.setLineDash([]);
}

function tvSymbol(ctx, x, y, sym, size, color, open, ring) {
  const r = size / 2;
  ctx.setLineDash([]);
  ctx.beginPath();
  if (sym === "up") { ctx.moveTo(x, y - r); ctx.lineTo(x + r, y + r * 0.8); ctx.lineTo(x - r, y + r * 0.8); ctx.closePath(); }
  else if (sym === "down") { ctx.moveTo(x, y + r); ctx.lineTo(x + r, y - r * 0.8); ctx.lineTo(x - r, y - r * 0.8); ctx.closePath(); }
  else if (sym === "diamond") { ctx.moveTo(x, y - r); ctx.lineTo(x + r, y); ctx.lineTo(x, y + r); ctx.lineTo(x - r, y); ctx.closePath(); }
  else if (sym === "x") {
    ctx.strokeStyle = color; ctx.lineWidth = 2;
    ctx.moveTo(x - r * 0.8, y - r * 0.8); ctx.lineTo(x + r * 0.8, y + r * 0.8);
    ctx.moveTo(x + r * 0.8, y - r * 0.8); ctx.lineTo(x - r * 0.8, y + r * 0.8); ctx.stroke();
    return;
  } else if (sym === "tick") {
    ctx.strokeStyle = color; ctx.lineWidth = open ? 1.5 : 3;
    ctx.moveTo(x - r, y); ctx.lineTo(x + r, y); ctx.stroke();
    return;
  } else { ctx.arc(x, y, r, 0, 2 * Math.PI); }
  if (open) { ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.stroke(); return; }
  ctx.fillStyle = color; ctx.fill();
  if (ring) { ctx.strokeStyle = ring; ctx.lineWidth = 1; ctx.stroke(); }
}

// --------------------------------------------------------------------------- //
// Legenda (OHLC baru pod krížom) a bublina kresby pod myšou
// --------------------------------------------------------------------------- //

function tvLegend(h, bar) {
  const b = bar || h.bars[h.bars.length - 1];
  if (!b) { h.legend.innerHTML = esc(h.title); return; }
  const f = v => Number(v).toLocaleString("en-US", { minimumFractionDigits: h.prec, maximumFractionDigits: h.prec });
  const col = b.c >= b.o ? GREEN : RED;
  const v = b.v != null && h.volume.data().length ? ` V <b>${Number(b.v).toLocaleString("en-US", { maximumFractionDigits: 0 })}</b>` : "";
  h.legend.innerHTML = `${h.title ? `<span class="tv-sym">${esc(h.title)}</span> ` : ""}<span class="muted">${utc(b.t).slice(0, 16)}</span>`
    + ` <span style="color:${col}">O <b>${f(b.o)}</b> H <b>${f(b.h)}</b> L <b>${f(b.l)}</b> C <b>${f(b.c)}</b></span>${v}`;
}

function tvSegDist(px, py, ax, ay, bx, by) {
  const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy;
  const t = L ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / L)) : 0;
  return Math.hypot(px - ax - t * dx, py - ay - t * dy);
}

function tvHover(h, p) {
  if (!p || !p.point || p.point.x < 0 || p.point.y < 0) { h.tip.hidden = true; tvLegend(h, null); return; }
  const lg = p.logical != null ? Math.round(p.logical) : -1;
  tvLegend(h, h.bars[lg] || null);
  const { x, y } = p.point, hits = [];
  for (const s of h.shapes) {
    if (!s.tip) continue;
    if (s.t === "mark" || s.t === "label") {
      const a = tvX(h, s.x), b = tvY(h, s.y);
      if (a == null || b == null) continue;
      const d = Math.hypot(x - a, y - b);
      if (d <= (s.size || 10) / 2 + 4 || (s.t === "label" && Math.abs(x - a) < 30 && Math.abs(y - b) < 16)) hits.push([0, d, s]);
    } else if (s.t === "line") {
      const a = tvX(h, s.x1), b = tvX(h, s.x2), y1 = tvY(h, s.y1), y2 = tvY(h, s.y2);
      if (a == null || b == null || y1 == null || y2 == null) continue;
      const d = tvSegDist(x, y, a, y1, b, y2);
      if (d <= 4) hits.push([1, d, s]);
    } else if (s.t === "box") {
      const a = tvX(h, s.x1), b = tvX(h, s.x2), y1 = tvY(h, s.y1), y2 = tvY(h, s.y2);
      if (a == null || b == null || y1 == null || y2 == null) continue;
      if (x >= Math.min(a, b) && x <= Math.max(a, b) && y >= Math.min(y1, y2) && y <= Math.max(y1, y2)) hits.push([2, Math.abs(b - a) * Math.abs(y2 - y1), s]);
    }
  }
  if (!hits.length) { h.tip.hidden = true; return; }
  hits.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const seen = new Set(), tips = [];
  for (const [, , s] of hits) { if (!seen.has(s.tip)) { seen.add(s.tip); tips.push(s.tip); } if (tips.length >= 3) break; }
  h.tip.innerHTML = tips.join("<hr>");
  h.tip.hidden = false;
  const W = h.el.clientWidth, tw = h.tip.offsetWidth, th = h.tip.offsetHeight;
  h.tip.style.left = `${x + 14 + tw > W - 60 ? Math.max(0, x - 14 - tw) : x + 14}px`;
  h.tip.style.top = `${Math.max(0, Math.min(y + 14, h.el.clientHeight - th - 30))}px`;
}
