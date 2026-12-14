"""Report experimentálnej kalibrácie alternatív (`alternatives.alt_job`, stage `alt…`). Varianty sa skladajú
z komponentov zmeraných na tých istých svetoch (párovo); definície sú v `docs/audity/2026-12-14-alternativy-smernice/
00_METODIKA.md` a menia sa len novým, evidovaným experimentom."""

from __future__ import annotations

import collections
import statistics
from typing import Any, Callable, Iterable

from .alternatives import WF_SCHEMES
from .report import wilson

__all__ = ["alt_report", "VARIANTS", "approved"]

K5 = ("prod", "none", "best")
SCHEMES = tuple(s[0] for s in WF_SCHEMES)
GATES = ("hard", "diag", "perf")
VARIANTS = tuple(f"{a}|{b}|{c}" for a in K5 for b in SCHEMES for c in GATES)
PROD = "prod|prod|hard"
REF = "stable-binary-pf1.30-n1000-MNQ"
SECONDARY = ("stable-binary-pf1.50-n600-MNQ", "stable-binary-pf1.25-n2000-MNQ")
CRIT = ("pf_ok", "wfe_ok", "positive_ok", "stable_ok")
CRIT_NAME = {"pf_ok": "PF OOS", "wfe_ok": "WFE", "positive_ok": "kladné okná", "stable_ok": "stabilita"}
STEPS = ("k4", "k5", "k6", "k9", "k8")
STEP_NAME = {"k4": "4 ladenie", "k5": "5 plató", "k6": "6 WF", "k9": "9 odolnosť", "k8": "8 trezor"}


def _vn(v: str) -> str:
    """Meno variantu do tabuľky (zvislá čiara by rozdelila bunku)."""
    return v.replace("|", " · ")


def _kind(sid: str) -> str:
    return sid.split("-")[0]


def no_edge(sid: str) -> bool:
    """Svet bez výhody: bez hrubej (`null`, `rnull`) alebo bez čistej (stabilná výhoda s čistým PF 1,00)."""
    return _kind(sid) in ("null", "rnull") or "-pf1.00-" in sid


def step_ok(r: dict[str, Any], step: str, v: str) -> bool:
    k5, sch, gate = v.split("|")
    st = r.get("steps") or {}
    if step == "k5":
        return k5 == "none" or bool(((st.get("k5") or {}).get(k5) or {}).get("passed"))
    if step == "k6":
        return bool(((st.get("k6") or {}).get(sch) or {}).get(gate))
    return bool((st.get(step) or {}).get("passed"))


def approved(r: dict[str, Any], v: str) -> bool:
    return all(step_ok(r, s, v) for s in STEPS)


def false_approval(r: dict[str, Any], v: str) -> bool:
    t = (r.get("truth") or {}).get("cand_net_B")
    return approved(r, v) and (t is None or t <= 0)


def _p(k: int, n: int, short: bool = False) -> str:
    if n == 0:
        return "—"
    p, lo, hi = wilson(k, n)
    if short:
        return f"{p * 100:.0f} ({lo * 100:.0f}–{hi * 100:.0f})"
    return f"{p * 100:.1f} % ({lo * 100:.1f}–{hi * 100:.1f}) n={n}"


def _rate(rows: list[dict[str, Any]], f: Callable[[dict[str, Any]], bool], short: bool = False) -> str:
    return _p(sum(1 for r in rows if f(r)), len(rows), short)


def _cost(rows: list[dict[str, Any]], v: str) -> float:
    k5, sch, _ = v.split("|")
    parts = ["k4", "k9", "k8", f"k6_{sch}"] + ([f"k5_{k5}"] if k5 != "none" else [])
    xs = [sum(float((r.get("times") or {}).get(p) or 0.0) for p in parts) for r in rows]
    return statistics.mean(xs) if xs else 0.0


def _by(rows: Iterable[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for r in rows:
        out[r["scenario"]].append(r)
    return out


def _edge_rows(by: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    return [r for sid, rs in by.items() if not no_edge(sid) for r in rs]


def select_variants(by: dict[str, list[dict[str, Any]]]) -> list[str]:
    """Pravidlo výberu z metodiky (§ 9): 0 falošných schválení vo svetoch bez výhody, ≤ 1 % falošných medzi
    schválenými; poradie podľa sily pri referenčnej výhode, potom podľa priemernej sily."""
    fp = [r for sid, rs in by.items() if no_edge(sid) for r in rs]
    edge = _edge_rows(by)
    allr = fp + edge
    ref = by.get(REF, [])
    ok = []
    for v in VARIANTS:
        if any(approved(r, v) for r in fp):
            continue
        appr = [r for r in allr if approved(r, v)]
        if appr and sum(false_approval(r, v) for r in appr) / len(appr) > 0.01:
            continue
        ok.append((sum(approved(r, v) for r in ref), sum(approved(r, v) for r in edge), v))
    ok.sort(key=lambda x: (-x[0], -x[1], x[2]))
    return [v for *_, v in ok]


def _summary(by: dict[str, list[dict[str, Any]]], variants: list[str]) -> list[str]:
    fp = [r for sid, rs in by.items() if no_edge(sid) for r in rs]
    edge = _edge_rows(by)
    allr = fp + edge
    out = ["| variant (plató · WF · brána) | FP: 🟡 bez výhody | falošné medzi schválenými | sila ref. PF 1,30 / 1 000 "
           "| PF 1,50 / 600 | PF 1,25 / 2 000 | sila všetky s výhodou | s / svet |", "|---|---|---|---|---|---|---|---|"]
    for v in variants:
        appr = [r for r in allr if approved(r, v)]
        out.append(f"| `{_vn(v)}`{' (produkcia)' if v == PROD else ''} | {_rate(fp, lambda r: approved(r, v))} | "
                   f"{_p(sum(false_approval(r, v) for r in appr), len(appr))} | "
                   f"{_rate(by.get(REF, []), lambda r: approved(r, v))} | "
                   + " | ".join(_rate(by.get(s, []), lambda r: approved(r, v), True) for s in SECONDARY)
                   + f" | {_rate(edge, lambda r: approved(r, v), True)} | {_cost(allr, v):.1f} |")
    return out


def _r1(by: dict[str, list[dict[str, Any]]]) -> list[str]:
    out = ["## R1 — delenie WF (plató `prod`, brána `hard`)", "",
           "Bunky: P(🟡) v %, 95 % CI. Riadky bez výhody = falošné schválenie, ostatné = sila. Pod tabuľkou K a OOS "
           "obchodov na okno (medián) na referenčnej výhode.", ""]
    out += ["| scenár | " + " | ".join(SCHEMES) + " |", "|---|" + "---|" * len(SCHEMES)]
    for sid in sorted(by, key=lambda s: (not no_edge(s), s)):
        rs = by[sid]
        out.append(f"| {sid} | " + " | ".join(_rate(rs, lambda r, s=s: approved(r, f"prod|{s}|hard"), True)
                                             for s in SCHEMES) + " |")
    ref = by.get(REF, [])

    def med(key: str, s: str) -> str:
        xs = [((r["steps"].get("k6") or {}).get(s) or {}).get(key) for r in ref]
        xs = [x for x in xs if x is not None]
        return f"{statistics.median(xs):g}" if xs else "—"

    out.append("| K (ref.) | " + " | ".join(med("K", s) for s in SCHEMES) + " |")
    out.append("| OOS obchodov / okno (ref.) | " + " | ".join(med("oos_trades_med", s) for s in SCHEMES) + " |")
    out.append("| epoch / okno (ref.) | " + " | ".join(med("epochs", s) for s in SCHEMES) + " |")
    skipped = collections.Counter()
    for rs in by.values():
        for r in rs:
            for s in SCHEMES:
                if ((r["steps"].get("k6") or {}).get(s) or {}).get("skipped"):
                    skipped[s] += 1
    if skipped:
        out += ["", "WF nevykonané (K < 2, neprejde): " + ", ".join(f"{s} {n}×" for s, n in skipped.items())]
    return out + [""]


def _criteria(by: dict[str, list[dict[str, Any]]]) -> list[str]:
    out = ["## R1 — prínos jednotlivých kritérií WF", "",
           "Len svety, kde kandidát prešiel krokmi 4 a 5 (`prod`), teda tie, ktoré WF naozaj posudzuje. „Bez X“ = ostatné "
           "tri kritériá; „len X“ = samotné X. Bez výhody = podiel prechodu WF (čím nižší, tým lepšia ochrana); "
           "s výhodou = stabilná výhoda PF 1,30–1,50 na MNQ.", ""]
    fp = [r for sid, rs in by.items() if no_edge(sid) for r in rs if step_ok(r, "k4", PROD) and step_ok(r, "k5", PROD)]
    pw = [r for sid, rs in by.items() if sid.startswith("stable-binary-pf1.3") or sid.startswith("stable-binary-pf1.5")
          for r in rs if sid.endswith("-MNQ") and step_ok(r, "k4", PROD) and step_ok(r, "k5", PROD)]
    cols = ["všetky 4"] + [f"bez {CRIT_NAME[c]}" for c in CRIT] + [f"len {CRIT_NAME[c]}" for c in CRIT]
    out += ["| delenie | svety | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
    for s in SCHEMES:
        for name, rows in (("bez výhody", fp), ("s výhodou", pw)):
            def g(r: dict[str, Any]) -> dict[str, Any]:
                return (r["steps"].get("k6") or {}).get(s) or {}
            cells = [_rate(rows, lambda r: all(g(r).get(c) for c in CRIT), True)]
            cells += [_rate(rows, lambda r, x=x: all(g(r).get(c) for c in CRIT if c != x), True) for x in CRIT]
            cells += [_rate(rows, lambda r, x=x: bool(g(r).get(x)), True) for x in CRIT]
            out.append(f"| {s} | {name} | " + " | ".join(cells) + " |")
    return out + [""]


def _r2(by: dict[str, list[dict[str, Any]]]) -> list[str]:
    fp = [r for sid, rs in by.items() if no_edge(sid) for r in rs]
    edge = _edge_rows(by)
    ref = by.get(REF, [])
    drift = by.get("drift-binary-pf1.50-n1000-MNQ", [])
    degrade = by.get("degrade-binary-pf1.50-n1000-MNQ", [])
    out = ["## R2 — stabilita parametrov (plató `prod`)", "",
           "`hard` = produkcia, `diag` = stabilita len evidovaná, `perf` = stabilita OOS výkonnosti namiesto vzdialenosti "
           "parametrov. Skoky parametrov sa evidujú vo všetkých variantoch (medián na referenčnej výhode).", "",
           "| delenie | brána | FP bez výhody | sila ref. | sila všetky | posun optima | slabnúca výhoda | medián skokov (ref.) |",
           "|---|---|---|---|---|---|---|---|"]
    for s in SCHEMES:
        js = [((r["steps"].get("k6") or {}).get(s) or {}).get("jumps") for r in ref]
        js = [x for x in js if x is not None]
        for gte in GATES:
            v = f"prod|{s}|{gte}"
            out.append(f"| {s} | {gte} | {_rate(fp, lambda r: approved(r, v), True)} | "
                       f"{_rate(ref, lambda r: approved(r, v), True)} | {_rate(edge, lambda r: approved(r, v), True)} | "
                       f"{_rate(drift, lambda r: approved(r, v), True)} | {_rate(degrade, lambda r: approved(r, v), True)} | "
                       f"{statistics.median(js) if js else '—'} |")
    return out + [""]


def _r3(by: dict[str, list[dict[str, Any]]], wf: list[str]) -> list[str]:
    fp = [r for sid, rs in by.items() if no_edge(sid) for r in rs]
    edge = _edge_rows(by)
    out = ["## R3 — plató (prínos k ochrane pred falošným schválením)", "",
           "Ten istý WF a brána, mení sa len krok 5. Prínos plató = rozdiel oproti `none` na tých istých svetoch "
           "(„zastavil navyše“ = svety, ktoré by bez plató prešli až do 🟡 a plató ich zastavilo).", "",
           "| WF · brána | plató | FP bez výhody | sila ref. | sila všetky | úzky vrch | izolované maximá | "
           "zastavil navyše: bez výhody / s výhodou |", "|---|---|---|---|---|---|---|---|"]
    for w in wf:
        for k5 in K5:
            v = f"{k5}|{w}"
            vn = f"none|{w}"
            extra_fp = sum(1 for r in fp if approved(r, vn) and not approved(r, v))
            extra_pw = sum(1 for r in edge if approved(r, vn) and not approved(r, v))
            out.append(f"| {_vn(w)} | {k5} | {_rate(fp, lambda r: approved(r, v), True)} | "
                       f"{_rate(by.get(REF, []), lambda r: approved(r, v), True)} | "
                       f"{_rate(edge, lambda r: approved(r, v), True)} | "
                       f"{_rate(by.get('narrow-binary-pf1.50-n1000-MNQ', []), lambda r: approved(r, v), True)} | "
                       f"{_rate(by.get('spike-binary-pf1.50-n1000-MNQ', []), lambda r: approved(r, v), True)} | "
                       f"{'—' if k5 == 'none' else f'{extra_fp} / {extra_pw}'} |")
    return out + [""]


def _steps(by: dict[str, list[dict[str, Any]]], variants: list[str]) -> list[str]:
    out = ["## Kroky po scenároch (kumulatívne / podmienené), R4 trezor", "",
           "Bunka: kumulatívna P(prešli všetky kroky po tento) / podmienená P(krok | predošlé prešli), v %. "
           "Stĺpec 8 = sila trezoru (R4) pri danom variante.", ""]
    for v in variants:
        out += [f"### `{_vn(v)}`{' (produkcia)' if v == PROD else ''}", "",
                "| scenár | n | " + " | ".join(STEP_NAME[s] for s in STEPS) + " | 🟡 (95 % CI) | skutočná čistá "
                "hodnota schválených (R, B) |", "|---|---|" + "---|" * (len(STEPS) + 2)]
        for sid in sorted(by, key=lambda s: (not no_edge(s), s)):
            rs = by[sid]
            cells, alive = [], rs
            for s in STEPS:
                nxt = [r for r in alive if step_ok(r, s, v)]
                cells.append(f"{len(nxt) / len(rs) * 100:.0f} / {len(nxt) / len(alive) * 100:.0f}" if alive else "— / —")
                alive = nxt
            tv = [(r.get("truth") or {}).get("cand_net_B") for r in alive]
            tv = [x for x in tv if x is not None]
            out.append(f"| {sid} | {len(rs)} | " + " | ".join(cells) + f" | {_p(len(alive), len(rs), True)} | "
                       f"{statistics.median(tv):+.3f} |" if tv else
                       f"| {sid} | {len(rs)} | " + " | ".join(cells) + f" | {_p(len(alive), len(rs), True)} | — |")
        out.append("")
    return out


def _r5(by: dict[str, list[dict[str, Any]]], variants: list[str]) -> list[str]:
    out = ["## R5 — režimové stratégie", "",
           "`runi` univerzálna výhoda, `rtrue` výhoda len pri pozorovanej vysokej volatilite, `rnull` bez výhody "
           "s filtrom (dolovanie období); pre porovnanie `null` bez filtra (1 000 obchodov). Filter kandidáta kroku 4: "
           "0 vypnutý, 1 nízka, 2 stredná, 3 vysoká volatilita.", "",
           "| scenár | krok 4 | filter kandidáta (0/1/2/3) | " + " | ".join(f"🟡 `{_vn(v)}`" for v in variants) + " |",
           "|---|---|---|" + "---|" * len(variants)]
    for sid in ("runi-binary-pf1.50-n1000-MNQ", "rtrue-binary-pf1.50-n1000-MNQ", "rnull-binary-pf0-n1000-MNQ",
                "null-binary-pf0-n1000-MNQ"):
        rs = by.get(sid, [])
        if not rs:
            continue
        c = collections.Counter(int((r.get("truth") or {}).get("cand_regf") or 0) for r in rs if "truth" in r)
        out.append(f"| {sid} | {_rate(rs, lambda r: step_ok(r, 'k4', PROD), True)} | "
                   f"{'/'.join(str(c.get(i, 0)) for i in range(4))} | "
                   + " | ".join(_rate(rs, lambda r, v=v: approved(r, v), True) for v in variants) + " |")
    return out + [""]


def _t2(rows: list[dict[str, Any]], variants: list[str]) -> list[str]:
    grp: dict[tuple[str, int], dict[str, dict[str, Any]]] = collections.defaultdict(dict)
    for r in rows:
        if r.get("t2"):
            base = r["scenario"]
            grp[(base, r["seed"])][r["t2"]] = r
    if not grp:
        return []
    out = ["## T2 — rýchly model proti plnému emulátoru", "",
           "„rýchly“ = pôvodný model (náklad 0,05 R, bez súbežnosti); „zjednotený“ = jedna pozícia naraz a náklad "
           "0,0329 R zmeraný emulátorom; emulátor = plný emulátor MultiCharts, fill v2 MNQ. Zhoda rozhodnutia kroku "
           "(prešiel / neprešiel, krok na vlastnom kandidátovi), v zátvorke smer nezhôd: len model / len emulátor.", ""]
    out += ["| scenár | variant | krok | zhoda rýchly–emu | zhoda zjednotený–emu |", "|---|---|---|---|---|"]
    by_scn: dict[str, list[dict[str, dict[str, Any]]]] = collections.defaultdict(list)
    for (sid, _seed), d in grp.items():
        if {"fast", "unified", "emu"} <= set(d):
            by_scn[sid].append(d)
    for sid, ds in sorted(by_scn.items()):
        for v in variants:
            for s in (*STEPS, "🟡"):
                f = (lambda r, s=s, v=v: approved(r, v)) if s == "🟡" else (lambda r, s=s, v=v: step_ok(r, s, v))
                cells = []
                for m in ("fast", "unified"):
                    agree = sum(f(d[m]) == f(d["emu"]) for d in ds)
                    only_m = sum(f(d[m]) and not f(d["emu"]) for d in ds)
                    only_e = sum(f(d["emu"]) and not f(d[m]) for d in ds)
                    cells.append(f"{_p(agree, len(ds), True)} ({only_m} / {only_e})")
                out.append(f"| {sid} | `{_vn(v)}` | {STEP_NAME.get(s, s)} | " + " | ".join(cells) + " |")
        tr = [(d["emu"]["steps"].get("k4") or {}).get("trades") for d in ds]
        tu = [(d["unified"]["steps"].get("k4") or {}).get("trades") for d in ds]
        tf = [(d["fast"]["steps"].get("k4") or {}).get("trades") for d in ds]
        if all(x is not None for x in tr + tu + tf):
            out.append(f"| {sid} | — | obchody kandidáta na L (medián) | rýchly {statistics.median(tf):g}, "
                       f"zjednotený {statistics.median(tu):g} | emulátor {statistics.median(tr):g} |")
    secs = {m: [d[m].get("seconds") or 0 for ds in by_scn.values() for d in ds] for m in ("fast", "unified", "emu")}
    out += ["", "Čas na svet (medián): " + ", ".join(f"{m} {statistics.median(x):.0f} s" for m, x in secs.items() if x)]
    return out + [""]


def alt_report(stage: str, rows: list[dict[str, Any]], cal: dict[str, Any]) -> str:
    from .report import _failures

    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    main = [r for r in ok if not r.get("t2") or r.get("t2") == "fast"]
    # T2 „fast“ svety sú bežné behy rýchleho modelu; do hlavných tabuliek ich berieme len ak scenár nemá vlastné
    main_keys = {(r["scenario"], r["seed"]) for r in ok if not r.get("t2")}
    main = [r for r in main if not r.get("t2") or (r["scenario"], r["seed"]) not in main_keys]
    by = _by(main)
    walls = [r["wall"] for r in ok if r.get("wall")]
    sel = select_variants(by)
    top = [PROD] + [v for v in sel if v != PROD][:3]
    lines = [f"# Alternatívy smernice V2 — {stage}", "",
             f"Behov {len(ok)} (chýb {len(errs)}), {sum(walls) / 3600:.2f} h jadra, medián {statistics.median(walls) if walls else 0:.1f} s. "
             f"Svetov v hlavných tabuľkách {len(main)}; variantov {len(VARIANTS)}.", ""]
    lines += _failures(errs)
    lines += ["## Súhrn: vybrané varianty", "",
              f"Pravidlo výberu (metodika § 9): 0 falošných schválení bez výhody, ≤ 1 % falošných medzi schválenými, "
              f"poradie podľa sily pri referenčnej výhode `{REF}`. Spĺňa ho {len(sel)} z {len(VARIANTS)} variantov. "
              "Výber z 90 variantov na tých istých svetoch je optimisticky skreslený — overuje sa až na potvrdzovacích "
              "seedoch.", ""]
    lines += _summary(by, top) + [""]
    lines += ["### Všetky varianty", ""] + _summary(by, list(VARIANTS)) + [""]
    lines += _r1(by) + _criteria(by) + _r2(by)
    wf_r3 = ["prod|hard"] + [v.split("|", 1)[1] for v in sel if v.split("|", 1)[1] != "prod|hard"][:2]
    lines += _r3(by, list(dict.fromkeys(wf_r3)))
    lines += _r5(by, top) + _steps(by, top) + _t2(ok, top)
    return "\n".join(lines) + "\n"
