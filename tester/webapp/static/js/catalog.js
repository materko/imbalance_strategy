/* TradeBot Backtester — karta Stratégie: katalóg stratégií s profilmi a najlepším behom.
 * Dáta z /api/catalog (stratégia → profily po skupinách + najlepší beh z histórie). Každá stratégia má
 * vlastnú kartu, C# porty (`tksnet`, `tksneteod`) sa do karty predlohy nezlučujú, trh a typ je
 * `strategyClass` zo settings.js — ten istý, ktorý triedi výber stratégie vo formulári. */
"use strict";

const cat = { data: null, deployments: [], smernica: [], market: "", type: "", sort: "stav", query: "",
  state: "", drawer: null, tab: "all" };

/** Stav podľa SMERNICE V2 (U9/U10): počíta ho skript z registra (`tester.robust … --save` -> `_robust.status`),
 *  webapp ho len ukazuje. Stav stratégie = najlepší stav jej profilov, inak jej hypotéz; nezmeraná = „—“. */
const CAT_STAV = {
  "✅": ["✅ schválená", "on", "brány, trezor a podpis používateľa v registri"],
  "🟡": ["🟡 demo", "new", "rozhodujúce brány prešli (bez trezoru, legacy alebo zo štúdie) — demo, malá veľkosť"],
  "⏳": ["⏳ čaká", "port", "chýba krok smernice alebo meranie"],
  "⚠": ["⚠ legacy", "off", "legacy so zápornou správou"],
  "❌": ["❌ uzavretá", "off", "neprešla bránou — hypotéza uzavretá, nič sa nemaže"],
};
/** SMERNICA §20 bod 5 (18. 12. 2026, „Len zobraziť“): poznámka pri hypotéze s behom so značkou §17; stav nemení. */
function catS17Badge(note) {
  return note ? `<span class="cat-badge new" title="${esc(note)}">netestovateľná podľa §17</span>` : "";
}
const CAT_STAV_RANK = { "✅": 0, "🟡": 1, "⏳": 2, "⚠": 3, "❌": 4 };
function catStage(f) {
  const st = f.profiles.map(p => (p.v2 || {}).stav).filter(Boolean);
  return st.length ? st.sort((a, b) => CAT_STAV_RANK[a] - CAT_STAV_RANK[b])[0] : ((f.hyp || {}).stav || "");
}
/** Najlepší PF v2 rodiny na L — druhý kľúč poradia podľa stavu (haircut je podľa §13 len informácia); rok A ani
 *  trezor nie. */
const catPfV2 = f => Math.max(-1, ...f.profiles.map(p => (p.v2 || {}).pf_v2 ?? -1));

/** Filter Stav: "" = všetky, run = len bežiace, stop = nasadené, ale zastavené; ďalej stavy SMERNICE V2 a nezmerané. */
// druhy stratégií v poradí sekcie Nové (`tradebot.strategies.base.DRUHY`)
const DRUHY = [["Momentum", "Pokračovanie silného pohybu"], ["Trend Following", "Nasledovanie trendu"],
  ["Mean Reversion", "Návrat ceny k priemeru"], ["Reversal", "Obrat trendu"],
  ["Order Flow", "Agresivita kupujúcich a predávajúcich"], ["Session & Time", "Časové správanie trhu"],
  ["Intermarket", "Vzťahy medzi inštrumentmi"], ["Volatility", "Zmeny volatility"], ["Gap", "Cenové medzery"],
  ["Pullback", "Korekcie v trende"]];
const CAT_STATES = { run: f => f.running.length > 0, stop: f => f.deps.length > 0 && !f.running.length,
  "✅": f => catStage(f) === "✅", "🟡": f => catStage(f) === "🟡", "⏳": f => catStage(f) === "⏳",
  "⚠": f => catStage(f) === "⚠", "❌": f => catStage(f) === "❌", none: f => !catStage(f), new: f => f.isNew };

/** Skupiny profilov. Skupina „prešiel smernicou“ (smernica V1, čísla z roka A) je zrušená (§13); stav dáva register. */
const CAT_GROUPS = { repo: "repozitár", user: "vlastný" };

/** Zisk na jednotku drawdownu — to isté poradie, akým backend vyberá najlepší beh. */
const catScore = b => b ? (b.pnl_pct || 0) / Math.max(b.max_drawdown_pct || 0, 1) : -Infinity;
const catNum = (v, d = 1) => v === null || v === undefined || Number.isNaN(v) ? "—"
  : Number(v).toLocaleString("sk-SK", { minimumFractionDigits: d, maximumFractionDigits: d });
const catSigned = (v, d = 1) => v === null || v === undefined ? "—" : `${v > 0 ? "+" : ""}${catNum(v, d)}`;

/** Nasadenie naozaj beží: je aktívne a jeho inštancia v spoole žije (ping alebo udalosť nedávno, aj keď trh stojí). */
const catDepRunning = d => !!(d.active && d.live && d.live.alive);

/** Jedno nasadenie do tooltipu: účet · stratégia · profil — stav. */
function catDepLine(d) {
  const why = catDepRunning(d) ? (d.live.state === "closed" ? "beží, trh stojí" : "beží")
    : !d.active ? (d.mode === "paused" ? "pozastavené" : "vypnuté") : "aktívne, ale inštancia mlčí";
  return `${d.account || "účet"} · ${d.strategy} · ${d.profile || "—"} — ${why}`;
}

/** Štítky rodiny: ● BEŽÍ / ■ ZASTAVENÁ (nasadenia na účtoch, tooltip po jednom) a C# port.
 *  Tie isté na karte katalógu aj v hlavičke okna Hodnotenie. */
function catLiveBadges(f) {
  const n = a => a.length > 1 ? ` · ${a.length}` : "";
  return [
    f.running.length ? `<span class="cat-badge on" title="${esc(f.running.map(catDepLine).join("\n"))}">● BEŽÍ${n(f.running)}</span>` : "",
    f.stopped.length ? `<span class="cat-badge off" title="${esc(f.stopped.map(catDepLine).join("\n"))}">■ ZASTAVENÁ${n(f.stopped)}</span>` : "",
    f.live ? '<span class="cat-badge port" title="má C# port — pripravená na NinjaTrader 8 a MetaTrader 5">C#</span>' : "",
  ].join("");
}

/** Karta za každú stratégiu (kľúč) s jej profilmi, najlepším behom a stavom. Stav = najlepší stav profilov,
 *  inak stav hypotéz automatu z registra (`hyp` zo servera). */
function catFamilies(rows) {
  // Každá stratégia (kľúč) má vlastnú kartu — C# porty a kópie pre iný trh sa do karty predlohy nezlučujú
  // (používateľ 8. 12. 2026); karta predlohy ich len vymenuje ako odkazy.
  const sel = r => r.selected !== false;
  return rows.map(r => ({ key: r.key, members: [r] })).map(f => {
    const head = f.members[0];
    const ports = rows.filter(m => m.key !== f.key && baseStrategyKey(m.key) === f.key);
    const profiles = f.members.flatMap(m => m.profiles.map(p => ({ ...p, strategy: m.key })));
    const best = f.members.map(m => m.best && { ...m.best, strategy: m.key })
      .filter(Boolean).sort((a, b) => catScore(b) - catScore(a))[0] || null;
    const [market, type] = strategyClass(f.key);
    const counts = { repo: 0, user: 0 };
    for (const p of profiles) counts[p.group] = (counts[p.group] || 0) + 1;
    const memberKeys = new Set(f.members.map(m => m.key));
    // všetky nasadenia rodiny na účtoch (aj pozastavené), z nich bežiace = aktívne a inštancia žije
    const deps = cat.deployments.filter(d => memberKeys.has(d.strategy));
    const running = deps.filter(catDepRunning), stopped = deps.filter(d => !catDepRunning(d));
    for (const p of profiles) {
      const mine = deps.filter(d => d.profile === p.name && d.strategy === p.strategy);
      p.deployed = mine.length; p.running = mine.filter(catDepRunning).length;
    }
    // úlohy automatu smernice na hube (karta Hub) pre túto rodinu: kľúč stratégie z hlavičky hypotézy
    const tasks = cat.smernica.filter(t => memberKeys.has(t.key) && (t.status === "queued" || t.status === "running"));
    return {
      deps, running, stopped, tasks,
      key: f.key, hyp: head.hyp || null, isNew: f.members.some(m => m.is_new), added: head.added || null,
      druh: head.druh || "",
      title: head.title, lead: head.lead || "", hasExplainer: !!head.has_explainer,
      ports, profiles, best, counts, market, type,
      live: ports.some(p => p.csharp) || head.csharp,
      runs: f.members.reduce((s, m) => s + (m.runs || 0), 0),
      lastRun: f.members.map(m => m.last_run || "").sort().pop() || "",
      kind: strategyMarketType(baseStrategyKey(f.key))[1] || "",
      other: !sel(head),
    };
  });
}

/** Poradie profilov v karte aj v paneli = poradie servera (`rank`, `api/catalog.profile_order`): stav SMERNICE V2,
 *  potom PF v2 na L. Nikdy PF z titulu (stará smernica radila podľa roka A) ani rok A / trezor. */
function catProfileSort(a, b) {
  return (a.rank ?? 1e9) - (b.rank ?? 1e9) || a.name.localeCompare(b.name);
}

/** PF / WR profilu z najlepšieho behu v histórii (len informácia; PF z titulu starej smernice sa neukazuje — bol
 *  z roka A). Stav a PF po haircute nesie `p.v2`. */
function catProfileStats(p) {
  const r = p.best_run;
  if (r) return { pf: r.profit_factor, wr: r.winrate, extra: `${catSigned(r.pnl_pct)} %`, src: `beh ${r.id}` };
  return null;
}

/** Stĺpce SMERNICE V2 profilu v paneli: stav, PF v2, PF po haircute, DSR, PBO, N / N_eff, t / t_req a k, Sortino,
 *  obchody za rok, roky L s PF > 1, MC 95 % DD, iné trhy a rok A (sivou, len kontrola). Rozhodujúca brána, ktorá
 *  neprešla, je červená; DSR, PBO, haircut a Sortino sú podľa §13 len informácia (sivou, značka „info", nikdy
 *  červené); nespočítaná „—" (nikdy 0). Čísla sú kópia stavu registra (`tester.overfit status --profile`). */
function catV2Cells(p) {
  const v = p.v2 || { fail: {}, info: [] }, f = v.fail || {};
  const info = k => (v.info || []).includes(k) ? ' <small class="cat-badge port" title="len informácia (§13)">info</small>' : "";
  const cell = (val, bad, tip, extra = "") => `<td class="num${bad ? " neg" : ""}${extra}" title="${esc(tip)}">${val}</td>`;
  const n = (x, d = 2) => x == null ? "—" : catNum(x, d);
  const st = v.stav ? CAT_STAV[v.stav] : null;
  return [
    `<td title="${esc(st ? `${st[2]}${v.stav_reason ? ` — ${v.stav_reason}` : ""}${v.date ? ` (${v.date})` : ""}` : "nezmerané — python -m tester.robust … --save")}">${st ? esc(v.stav) : "—"}${catS17Badge(v.s17)}</td>`,
    cell(n(v.pf_v2), false, "PF po nákladoch fill v2 na L"),
    cell(n(v.pf_live) + info("haircut"), false, "PF po haircute Harvey–Liu — len informácia (§13)", " muted"),
    cell(`${n(v.dsr_neff)} / ${n(v.dsr)}` + info("dsr"), false, "DSR pri N_eff / pri surovom N — len informácia (§13)", " muted"),
    cell(n(v.pbo) + info("pbo"), false, "PBO — CSCV, 16 blokov mesačného PnL — len informácia (§13)", " muted"),
    cell(`${v.n ?? "—"} / ${v.n_eff ?? "—"}`, false, "N konfigurácií v registri / N_eff (zhluky mesačného PnL)"),
    cell(`${n(v.t)} / ${n(v.t_req)}${v.k != null ? ` <small>k ${v.k}</small>` : ""}`, f.t,
      "t na trezore / t_req — FDR BHY nad k_eff trhu (§13)"),
    cell(n(v.sortino) + info("sortino"), false, "Sortino z walk-forward OOS a trezorov — len informácia (§13)", " muted"),
    cell(`${n((v.years || {}).mean ?? v.trades_year, 0)}${(v.years || {}).min_year != null ? ` <small>min ${n(v.years.min_year, 0)}</small>` : ""}`,
      f.trades_year, "obchody za rok na L: ≥ 50 v každom roku (neúplný rok pomerne, §16)"),
    cell(v.years && v.years.n ? `${v.years.positive}/${v.years.n}` : "—", f.years,
      `roky L s PF > 1: treba ⌈2/3⌉${v.years && v.years.n ? ` = ${v.years.need}` : ""} (§13)`),
    cell(v.mc_dd95 != null ? `${n(v.mc_dd95, 1)} %` : "—", false, "Monte Carlo: 95 % najväčší pokles dennej equity"),
    cell(`${n(v.other_related)} / ${n(v.other_type)}`, f.other_related || f.other_type,
      "iné trhy (krok 8c): príbuzný trh PF ≥ 0,95 / iný typ trhu PF ≥ 1,05"),
    cell(n(v.year_a), false, "rok A 2025-09-04 – 2026-09-03 — len negatívna kontrola, do poradia ani súčtov nejde", " muted"),
  ].join("");
}

function catSpark(eq) {
  if (!eq || eq.length < 2) return '<div class="cat-spark empty muted small">bez krivky</div>';
  const w = 240, h = 46, min = Math.min(0, ...eq), max = Math.max(0, ...eq), span = max - min || 1;
  const pts = eq.map((v, i) => `${(i / (eq.length - 1) * w).toFixed(1)},${(h - (v - min) / span * h).toFixed(1)}`);
  const zero = (h - (0 - min) / span * h).toFixed(1);
  const cls = eq[eq.length - 1] >= 0 ? "pos" : "neg";
  return `<svg class="cat-spark ${cls}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">
    <line x1="0" x2="${w}" y1="${zero}" y2="${zero}" class="zero"/>
    <polygon points="0,${zero} ${pts.join(" ")} ${w},${zero}" class="area"/>
    <polyline points="${pts.join(" ")}" class="line"/></svg>`;
}

/** Krátke meno profilu. Starý popis smernice V1 nesie aj čísla z roka A („NOA 1 C# · PF 1,82 · …"); ostane len
 *  prvý úsek. */
function catProfileName(p) {
  const t = p.title || p.name.replace(/^(PRESIEL_SMERNICAMI_|SMERNICE_CS_)/, "").replace(/_/g, " ");
  return t.split(" · ")[0];
}

/** Čísla z registra naj profilu (SMERNICA V2 a §13): PF v2 na L, roky s PF > 1, obchody za rok a trezor. */
function catRegLine(p) {
  const v = (p && p.v2) || {}, y = v.years || {};
  if (!v.stav) return "";
  const n = (x, d = 2) => x == null ? "—" : catNum(x, d);
  const bad = c => c ? ' class="neg"' : "";
  return `<div class="cat-best small" title="z registra (python -m tester.overfit status): rozhodujú trezor, odolnosť, walk-forward, roky a obchody na L">
    register: PF v2 na L <b>${n(v.pf_v2)}</b>
    · roky PF &gt; 1 <b${bad((v.fail || {}).years)}>${y.n ? `${y.positive}/${y.n}` : "—"}</b>${y.n ? ` <small>(treba ${y.need})</small>` : ""}
    · obch/rok <b${bad((v.fail || {}).trades_year)}>${n(y.mean ?? v.trades_year, 0)}</b>${y.min_year != null ? ` <small>(min ${n(y.min_year, 0)})</small>` : ""}
    · trezor <b${bad((v.fail || {}).t)}>${v.t != null ? `t ${n(v.t)} / ${n(v.t_req)}` : "—"}</b></div>`;
}

/** Úloha automatu smernice na hube: krok, postup a odhad. */
function catTaskBadge(f) {
  return f.tasks.map(t => {
    const krok = SMERNICA_KROK[t.step] || t.step || "čaká";
    const eta = t.eta_seconds ? ` · ~${fmtEta(t.eta_seconds)}` : "";
    return `<span class="cat-badge new" title="${esc(`automat smernice: ${t.hypothesis} (${t.submitter || "—"})${t.error ? ` — chyba: ${t.error}` : ""}`)}">⚙ ${esc(t.status === "queued" ? "v rade" : krok)}${t.total ? ` ${t.done || 0}/${t.total}` : ""}${esc(eta)}</span>`;
  }).join("");
}

/** Jeden profil rodiny — „naj": nasadený naživo, potom zo smernice, potom s najlepším behom (zisk / DD).
 *  Ten istý ukazuje karta aj okno hodnotenia, keď sa otvorí bez výberu. */
function catTopProfile(f) {
  const rank = p => [p.running > 0, p.deployed > 0, -(p.rank ?? 1e9)];
  const better = (x, y) => { const a = rank(x), b = rank(y); for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return b[i] > a[i] ? 1 : -1; return 0; };
  return [...f.profiles].sort(better)[0] || null;
}

function catCard(f) {
  const b = f.best, n = f.profiles.length;
  const seg = g => n ? (f.counts[g] / n * 100).toFixed(1) : 0;
  const top = [catTopProfile(f)].filter(Boolean);
  const kpi = (label, val, cls = "", tip = "") => `<div class="cat-kpi"${tip ? ` title="${esc(tip)}"` : ""}><span>${label}</span><b class="${cls}">${val}</b></div>`;
  const st = CAT_STAV[catStage(f)];
  const badges = (f.isNew ? `<span class="cat-badge new" title="nová stratégia${f.added ? ` — pribudla ${new Date(f.added * 1000).toLocaleDateString("sk-SK")}` : " — ešte nie je v gite"}">🆕 nová</span>` : "")
    + catLiveBadges(f) + catTaskBadge(f)
    + (st ? `<span class="cat-badge ${st[1]}" title="${esc(f.hyp && !f.profiles.some(p => (p.v2 || {}).stav)
        ? `hypotéza ${f.hyp.hypothesis}: ${f.hyp.reason}` : st[2])}">${esc(st[0])}</span>`
      : '<span class="cat-badge port" title="stav SMERNICE V2 nie je spočítaný (python -m tester.robust … --save)">— nezmerané</span>')
    + catS17Badge((f.hyp || {}).s17 || ((top[0] || {}).v2 || {}).s17);
  const ports = f.ports.length ? `<div class="cat-ports small muted">C# porty: ${f.ports.map(p =>
    `<button type="button" class="linkish" data-cat-open="${esc(p.key)}">${esc(p.key)}</button>`).join(", ")}</div>` : "";
  return `<article class="cat-card card" data-key="${esc(f.key)}" title="klik otvorí hodnotenie stratégie">
    <div class="cat-head">
      <div><h3 class="cat-title">${esc(f.title)}</h3>
        <div class="cat-tags"><span class="chip">${esc(f.market)}</span>${f.type ? `<span class="chip">${esc(f.type)}</span>` : ""}${badges}</div></div>
      <code class="muted small">${esc(f.key)}</code>
    </div>
    ${f.lead || f.hasExplainer ? `<p class="cat-lead small">${esc(f.lead)}${f.hasExplainer
      ? ` <button type="button" class="linkish" data-cat-explain="${esc(f.key)}" title="vysvetlivka: myšlienka, kedy vstupuje, stop a cieľ, hlavné nastavenia">Ako funguje?</button>` : ""}</p>` : ""}
    ${b ? `${catSpark(b.equity)}
    <div class="cat-best small muted">najlepší beh: ${esc(b.pair || "")} ${esc(b.timeframe || "")} · ${esc(b.timerange || "")}${b.strategy !== f.key ? ` · ${esc(b.strategy)}` : ""}</div>
    <div class="cat-kpis">
      ${kpi("Zisk", `${catSigned(b.pnl_pct)} %`, (b.pnl_pct || 0) >= 0 ? "pos" : "neg")}
      ${kpi("PF", catNum(b.profit_factor, 2))}
      ${kpi("RR", b.rr != null ? catNum(b.rr, 2) : "—")}
      ${kpi("Win", `${catNum(b.winrate)} %`)}
      ${kpi("DD", `${catNum(b.max_drawdown_pct)} %`)}
      ${kpi("BE", b.break_even_pct != null ? `${catNum(b.break_even_pct, 4)} %` : "—")}
    </div>
    ${b.r_n ? `<div class="cat-rline small" title="kde obchody najlepšieho behu v priemere zatvoria, v násobkoch rizika (vzdialenosti stopu); ${b.r_n} obchodov">
      Ø zatvára: zisk <b class="pos">${b.r_win != null ? `${catSigned(b.r_win, 2)} R` : "—"}</b> · strata <b class="neg">${b.r_loss != null ? `${catSigned(b.r_loss, 2)} R` : "—"}</b>
      · obchod <b>${catSigned(b.r_avg, 2)} R</b></div>` : ""}${catRegLine(top[0])}` : `${catRegLine(top[0])}<div class="cat-nobest muted small">Žiadny beh v histórii neprešiel sitom (aspoň 40 obchodov, PF &gt; 1, DD pod 35 %).
      Behov spolu: ${f.runs}.</div>`}
    <section class="cat-prof">
      <div class="cat-prof-head"><b>${n} ${n === 1 ? "profil" : n < 5 && n > 0 ? "profily" : "profilov"}</b>
        <span class="small muted">${f.counts.repo} repo · ${f.counts.user} vlastné</span></div>
      <div class="cat-bar" aria-hidden="true"><i class="g-repo" style="width:${seg("repo")}%"></i><i class="g-user" style="width:${seg("user")}%"></i></div>
      <ul class="cat-top">${top.map(p => { const s = catProfileStats(p); return `<li>
        <span class="small muted">naj</span><span class="cat-dot g-${p.group}" title="${CAT_GROUPS[p.group]}"></span>
        <button type="button" class="linkish cat-pname" data-cat-open="${esc(p.strategy)}" data-cat-profile="${esc(p.name)}" title="${esc(p.name)} — otvoriť v Novom behu">${esc(catProfileName(p))}</button>
        ${p.running ? '<span class="cat-badge on" title="tento profil beží naživo">beží</span>'
          : p.deployed ? '<span class="cat-badge off" title="tento profil je nasadený, ale nebeží">zastavený</span>' : ""}
        <span class="small muted num">${s ? `PF ${catNum(s.pf, 2)} · WR ${catNum(s.wr, 0)} %` : "bez behu"}${p.haircut && p.haircut.pf_live != null
          ? ` · <span title="PF po haircute Harvey–Liu (SMERNICA V2)">po haircute ${catNum(p.haircut.pf_live, 2)}</span>` : ""}${p.v2 && p.v2.stav
          ? ` · <span title="${esc((CAT_STAV[p.v2.stav] || [])[2] || "")}">${esc(p.v2.stav)}</span>${catS17Badge(p.v2.s17)}` : ""}</span></li>`; }).join("") || '<li class="muted small">žiadny profil — len Pine defaulty</li>'}</ul>
    </section>
    ${ports}
    <div class="cat-actions">
      <button type="button" class="ghost small" data-cat-report="${esc(f.key)}" title="výkon, analytika, posudok, nastavenie a behy — aj klik kamkoľvek na kartu">Hodnotenie</button>
      <button type="button" class="ghost small" data-cat-drawer="${esc(f.key)}"${n ? "" : " disabled"}>Profily (${n})</button>
      ${b ? `<button type="button" class="ghost small" data-cat-run="${esc(b.id)}" title="detail najlepšieho behu v Histórii">Najlepší beh</button>` : ""}
      <span class="spacer"></span>
      <button type="button" class="primary small" data-cat-open="${esc(f.key)}">Otestovať</button>
    </div>
    ${f.live || f.ports.length || (auditOf(f.key) && auditOf(f.key).csharp) ? "" : '<div class="cat-nocs" title="stratégia nemá C# jadro — na NinjaTrader 8 / MetaTrader 5 (live) ju treba najprv prepísať do jadra (docs/STRATEGIE.md, „Stratégia s jadrom v C#“)">⚙ treba prepísať do jadra (C#)</div>'}
  </article>`;
}

/** Nadpis stratégií mimo výberu webapp (bez C# jadra zo stránky výsledkov), ktoré idú dole. */
const CAT_OTHER_HEAD = "Ostatné stratégie — mimo výberu";
/** Skupina podľa typu: 0 trendové, 1 skalpovacie, 2 rangeové, 3 nezaradené, 4 ostatné (dole). */
const CAT_KIND_GROUPS = ["Trendové", "Skalpovacie", "Rangeové", "Nezaradené", CAT_OTHER_HEAD];
function catKindRank(f) {
  if (f.other) return 4;
  const i = TYPY.indexOf(f.kind);
  return i < 0 ? 3 : i;
}

function catFiltered() {
  const q = cat.query.trim().toLowerCase();
  const list = catFamilies(cat.data).filter(f =>
    (!cat.market || f.market === cat.market)
    && (!cat.type || (cat.type === "LIVE" ? f.deps.length > 0 : f.type === cat.type))
    && (!cat.state || CAT_STATES[cat.state](f))
    && (!q || [f.key, f.title, ...f.ports.map(p => p.key), ...f.profiles.map(p => p.name + " " + p.title)]
      .some(s => String(s).toLowerCase().includes(q))));
  const byStav = (a, b) => (CAT_STAV_RANK[catStage(a)] ?? 2.5) - (CAT_STAV_RANK[catStage(b)] ?? 2.5) || catPfV2(b) - catPfV2(a);
  // poradie len podľa registra (stav, PF v2 na L), typu, nasadenia, času a mena; poradie podľa najlepšieho behu
  // z histórie (zisk, PF, RR — beh môže byť z hocijakého obdobia) a podľa auditu V1 je zrušené (§13)
  const sorts = {
    stav: byStav,
    kind: (a, b) => catKindRank(a) - catKindRank(b) || byStav(a, b),
    live: (a, b) => b.running.length - a.running.length || b.deps.length - a.deps.length || (b.live - a.live) || byStav(a, b),
    recent: (a, b) => b.lastRun.localeCompare(a.lastRun),
    title: (a, b) => a.title.localeCompare(b.title, "sk"),
  };
  const by = sorts[cat.sort] || sorts.stav;
  // typ LIVE = nasadené na účtoch: najprv bežiace, potom zastavené, v rámci nich zvolené poradie
  if (cat.type === "LIVE") return list.sort((a, b) => (b.running.length > 0) - (a.running.length > 0) || by(a, b));
  return list.sort((a, b) => a.other - b.other || by(a, b));   // ostatné stratégie celkom dole
}

function catPills(el, values, current, attr) {
  el.innerHTML = ["", ...values].map(v =>
    `<button type="button" class="chip-btn${v === current ? " active" : ""}" data-${attr}="${esc(v)}">${esc(v || "Všetky")}</button>`).join("");
}

function renderCatalog() {
  if (!cat.data) return;
  const all = catFamilies(cat.data);
  const markets = [...TRHY, ...(all.some(f => f.market === "OSTATNÉ") ? ["OSTATNÉ"] : [])];
  catPills($("#cat-markets"), markets, cat.market, "cat-market");
  catPills($("#cat-types"), [...TYPY, "LIVE"], cat.type, "cat-type");
  $("#cat-states").innerHTML = [["", "Všetky"], ["new", "🆕 Nové"], ["run", "● Bežiace"], ["stop", "■ Zastavené"], ["✅", "✅"], ["🟡", "🟡"],
    ["⏳", "⏳"], ["⚠", "⚠"], ["❌", "❌"], ["none", "— nezmerané"]].map(([v, t]) =>
    `<button type="button" class="chip-btn${v === cat.state ? " active" : ""}" data-cat-state="${v}">${t}${v
      ? ` (${all.filter(CAT_STATES[v]).length})` : ""}</button>`).join("");
  const list = catFiltered();
  // stratégie bez dobrého behu, bez stavu v registri a bez úlohy automatu idú do zbaleného bloku na koniec
  // (pri LIVE nie: nasadená stratégia sa nesmie schovať do zbaleného bloku)
  const weak = f => cat.type !== "LIVE" && !cat.state && !f.best && !catStage(f) && !f.tasks.length && !f.isNew;
  const shown = list.filter(f => !weak(f)), rest = list.filter(weak);
  const nProf = all.reduce((s, f) => s + f.profiles.length, 0);
  const nRun = all.filter(f => f.running.length).length, nStop = all.filter(f => f.deps.length && !f.running.length).length;
  $("#cat-summary").textContent = `${list.length} z ${all.length} stratégií · ${nProf} profilov · ${all.filter(f => f.live).length} s C# portom`
    + (nRun ? ` · ${nRun} beží` : "") + (nStop ? ` · ${nStop} zastavených` : "");
  // pri poradí podľa typu nadpis pred každou skupinou; stratégie mimo výberu majú vlastný nadpis vždy
  let lastGroup = -1;
  if (cat.state === "new") {
    // sekcia Nové: skupiny podľa druhu stratégie (princíp), v poradí tabuľky používateľa (12. 12. 2026)
    const rank = f => { const i = DRUHY.findIndex(([d]) => d === f.druh); return i < 0 ? DRUHY.length : i; };
    const sorted = [...shown].sort((a, b) => rank(a) - rank(b) || a.title.localeCompare(b.title, "sk"));
    $("#cat-grid").innerHTML = sorted.map(f => {
      const g = rank(f), [name, why] = DRUHY[g] || ["Ostatné", ""];
      const head = g !== lastGroup ? `<h3 class="cat-group-head">${esc(name)} <span class="muted small">${esc(why)}`
        + ` (${sorted.filter(x => rank(x) === g).length})</span></h3>` : "";
      lastGroup = g;
      return head + catCard(f);
    }).join("") || '<div class="muted">Žiadna nová stratégia.</div>';
    $("#cat-rest").hidden = true;
    return;
  }
  $("#cat-grid").innerHTML = shown.map(f => {
    if (cat.sort !== "kind" && !f.other) return catCard(f);
    const rk = cat.sort === "kind" ? catKindRank : (x => x.other ? 4 : -1);
    const names = CAT_KIND_GROUPS;
    const g = rk(f), head = g !== lastGroup
      ? `<h3 class="cat-group-head">${esc(names[g])} <span class="muted small">(${shown.filter(x => rk(x) === g).length})</span></h3>` : "";
    lastGroup = g;
    return head + catCard(f);
  }).join("")
    || (rest.length ? "" : '<div class="muted">Filtru nezodpovedá žiadna stratégia.</div>');
  const restEl = $("#cat-rest");
  restEl.hidden = !rest.length;
  // keď žiadna stratégia nemá dobrý beh (napr. po odložení histórie), zbalená skupina by bola celá stránka
  if (!shown.length && rest.length) restEl.open = true;
  $("#cat-rest-count").textContent = rest.length;
  $("#cat-rest-grid").innerHTML = rest.map(catCard).join("");
}

function renderCatDrawer() {
  const f = catFamilies(cat.data).find(x => x.key === cat.drawer);
  if (!f) { $("#cat-drawer").hidden = true; return; }
  $("#cat-drawer-title").textContent = `${f.title} — profily`;
  const tabs = [["all", "Všetky", f.profiles.length], ...Object.entries(CAT_GROUPS).map(([g, t]) => [g, t, f.counts[g]])];
  $("#cat-drawer-tabs").innerHTML = tabs.map(([k, t, n]) =>
    `<button type="button" class="chip-btn${k === cat.tab ? " active" : ""}" data-cat-tab="${k}">${esc(t)} (${n})</button>`).join("");
  const rows = f.profiles.filter(p => cat.tab === "all" || p.group === cat.tab).sort(catProfileSort);
  $("#cat-drawer-rows").innerHTML = rows.map(p => {
    const s = catProfileStats(p);
    return `<tr>
      <td><span class="cat-dot g-${p.group}" title="${CAT_GROUPS[p.group]}"></span></td>
      <td><b>${esc(catProfileName(p))}</b><div class="small muted">${esc(p.name)}${p.strategy !== f.key ? ` · ${esc(p.strategy)}` : ""}</div></td>
      <td>${esc(p.pair)} ${esc(p.timeframe)}</td>
      <td class="num">${s ? catNum(s.pf, 2) : "—"}</td><td class="num">${s && s.wr != null ? `${catNum(s.wr, 0)} %` : "—"}</td>
      <td class="small muted">${s ? esc(s.extra) : "bez behu"}${s ? `<div title="odkiaľ sú čísla">${esc(s.src)}</div>` : ""}</td>
      ${catV2Cells(p)}
      <td><button type="button" class="ghost small" data-cat-open="${esc(p.strategy)}" data-cat-profile="${esc(p.name)}">Otestovať</button></td>
    </tr>`;
  }).join("") || '<tr><td colspan="20" class="muted">V tejto skupine nie je žiadny profil.</td></tr>';
  $("#cat-drawer").hidden = false;
}

/** Otvorí Nový beh so stratégiou (a profilom) — to isté, čo ručný výber vo formulári. */
async function catalogOpen(key, profile) {
  showView("new");
  const ss = $("#strategy");
  if (ss.value !== key) { ss.value = key; await ss.onchange(); }
  if (profile) { $("#profile").value = profile; await loadProfile(profile); }
}

async function loadCatalog(force = false) {
  if (cat.data && !force) { renderCatalog(); return; }
  $("#cat-grid").innerHTML = '<div class="muted">Načítavam stratégie, profily a históriu…</div>';
  try {
    // nasadenia naživo sú z hubu — bez hubu ostane katalóg bez nich
    const [c, deps, tasks] = await Promise.all([api("/api/catalog"), api("/api/live/deployments").catch(() => []),
      api("/api/hub/smernica").catch(() => [])]);
    cat.data = c.strategies;
    cat.deployments = Array.isArray(deps) ? deps : [];
    cat.smernica = Array.isArray(tasks) ? tasks : [];
    renderCatalog();
  } catch (e) {
    $("#cat-grid").innerHTML = `<div class="error">Katalóg sa nepodarilo načítať: ${esc(e.message)}</div>`;
  }
}

function initCatalog() {
  const view = $("#view-catalog");
  $("#cat-search").addEventListener("input", e => { cat.query = e.target.value; renderCatalog(); });
  $("#cat-sort").onchange = e => { cat.sort = e.target.value; renderCatalog(); };
  $("#cat-refresh").onclick = () => loadCatalog(true);
  const onClick = e => {
    const t = e.target.closest("button");
    // klik mimo tlačidla (a mimo odkazu či výberu textu) kamkoľvek na kartu otvorí hodnotenie
    if (!t) {
      const card = e.target.closest(".cat-card");
      if (card && !e.target.closest("a, #cat-drawer") && !String(window.getSelection?.() || "")) strategyReportOpen(card.dataset.key);
      return;
    }
    if (t.dataset.catMarket !== undefined) { cat.market = t.dataset.catMarket; renderCatalog(); }
    else if (t.dataset.catType !== undefined) { cat.type = t.dataset.catType; renderCatalog(); }
    else if (t.dataset.catState !== undefined) { cat.state = t.dataset.catState; renderCatalog(); }
    else if (t.dataset.catReport) { strategyReportOpen(t.dataset.catReport); }
    else if (t.dataset.catDrawer) { cat.drawer = t.dataset.catDrawer; cat.tab = "all"; renderCatDrawer(); }
    else if (t.dataset.catTab) { cat.tab = t.dataset.catTab; renderCatDrawer(); }
    else if (t.dataset.catRun) { showView("history"); openRun(t.dataset.catRun); }
    else if (t.dataset.catExplain) { explainerOpen(t.dataset.catExplain); }
    else if (t.dataset.catOpen) { $("#cat-drawer").hidden = true; catalogOpen(t.dataset.catOpen, t.dataset.catProfile || ""); }
  };
  // panel profilov je vnútri karty, takže jeho tlačidlá obslúži ten istý poslucháč
  view.addEventListener("click", onClick);
  $("#cat-drawer").addEventListener("click", e => { if (e.target.id === "cat-drawer") $("#cat-drawer").hidden = true; });
  $("#cat-drawer-close").onclick = () => { $("#cat-drawer").hidden = true; };
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && !$("#cat-drawer").hidden) $("#cat-drawer").hidden = true;
    // „/" skočí do hľadania, keď je katalóg otvorený a píše sa mimo poľa
    if (e.key === "/" && !view.hidden && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) {
      e.preventDefault(); $("#cat-search").focus();
    }
  });
}
