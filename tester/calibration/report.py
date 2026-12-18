"""Report kalibrácie z `runs.jsonl`: všetky miery s 95 % Wilsonovým intervalom.

- **Cesta smernice:** pre každý scenár marginálna, podmienená (všetky predošlé kroky prešli) a kumulatívna
  pravdepodobnosť prechodu krokmi 4 → 5 → 6 → 9 → 8 (poradie automatu). Konečný prechod = 🟡 z trezoru.
  Pri scenároch bez výhody (`null`, PF ≤ 1,00) je to miera falošného prechodu, inak sila; falošné zamietnutie = 1 − sila.
- **BEST proti PLATEAU** v kroku 4 (to isté hľadanie): podiel víťazov v optimálnej oblasti.
- **Optimalizátor:** P(víťaz v oblasti) podľa rozpočtu a tvaru, konvergencia, rozptyl medzi seedmi, čas.
- **Kúsky WF:** P(prechod), P(stabilita) podľa trhu pri produkčnom rozpočte a pri pevných 75 epochách na kúsok.
- **Stabilita:** súčasné pravidlo proti alternatívam pri stabilnej výhode a pri posune optima.
"""

from __future__ import annotations

import collections
import json
import math
import statistics
from pathlib import Path
from typing import Any, Iterable

__all__ = ["wilson", "write_report"]

ORDER = ("k4", "k5", "k6", "k9", "k8")
NAMES = {"k4": "4 ladenie", "k5": "5 plató", "k6": "6 WF", "k9": "9 odolnosť", "k8": "8 trezor"}


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float, float]:
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def _f(k: int, n: int) -> str:
    p, lo, hi = wilson(k, n)
    return "—" if n == 0 else f"{p * 100:.1f} % ({lo * 100:.1f}–{hi * 100:.1f}) n={n}"


def _load(path: Path) -> list[dict[str, Any]]:
    out, seen = [], {}
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        seen[r.get("key")] = r          # posledný záznam kľúča (opakovanie po chybe)
    out = list(seen.values())
    return out


def _passed(r: dict[str, Any], k: str) -> bool:
    return bool((r.get("steps") or {}).get(k, {}).get("passed"))


def _pipeline(rows: Iterable[dict[str, Any]], cal: dict[str, Any]) -> list[str]:
    by = collections.defaultdict(list)
    for r in rows:
        by[r["scenario"]].append(r)
    out = ["## Cesta smernice (rýchly model T1)", "",
           "Skutočný PF = čistý PF optima po nákladoch na nezávislej vzorke (pilot 1: 60 svetov, od pilotu 2: 100 svetov, "
           "1 000 000 obchodov), 95 % CI. "
           "Bunky: P(prechod), 95 % Wilson, n.", ""]
    head = "| scenár | skutočný PF L / B | " + " | ".join(f"{NAMES[k]} kumul." for k in ORDER) + " | 🟡 (konečný) |"
    out += [head, "|" + "---|" * (len(ORDER) + 3)]
    cond_lines = ["", "### Podmienená pravdepodobnosť (krok prešiel, keď všetky predošlé prešli)", "",
                  "| scenár | " + " | ".join(NAMES[k] for k in ORDER) + " |", "|" + "---|" * (len(ORDER) + 1)]
    marg_lines = ["", "### Marginálna pravdepodobnosť (krok zmeraný na kandidátovi kroku 4 bez ohľadu na predošlé)", "",
                  "| scenár | " + " | ".join(NAMES[k] for k in ORDER) + " | BEST v oblasti | PLATEAU v oblasti |",
                  "|" + "---|" * (len(ORDER) + 3)]
    for sid in sorted(by):
        rs = [r for r in by[sid] if "steps" in r]
        n = len(rs)
        c = cal.get(_cal_id(sid), {})
        tl, tb = (c.get("verify_L") or {}), (c.get("verify_B") or {})
        tpf = (f"{tl.get('pf', float('nan')):.2f} / {tb.get('pf', float('nan')):.2f}" if tl else "—")
        cum, cond, marg = [], [], []
        alive = rs
        for k in ORDER:
            nxt = [r for r in alive if _passed(r, k)]
            cond.append(_f(len(nxt), len(alive)))
            alive = nxt
            cum.append(_f(len(alive), n))
            meas = [r for r in rs if k in r["steps"]]
            marg.append(_f(sum(_passed(r, k) for r in meas), len(meas)))
        k4 = [r for r in rs if "k4" in r["steps"] and "best_in_region" in r["steps"]["k4"]]
        bi = _f(sum(bool(r["steps"]["k4"]["best_in_region"]) for r in k4), len(k4))
        pi = _f(sum(bool(r["steps"]["k4"]["plateau_in_region"]) for r in k4), len(k4))
        out.append(f"| {sid} | {tpf} | " + " | ".join(cum) + f" | {cum[-1]} |")
        cond_lines.append(f"| {sid} | " + " | ".join(cond) + " |")
        marg_lines.append(f"| {sid} | " + " | ".join(marg) + f" | {bi} | {pi} |")
    return out + cond_lines + marg_lines


def _cal_id(sid: str) -> str:
    return sid.replace("drift-", "stable-", 1)


def _summary_rates(rows: list[dict[str, Any]]) -> list[str]:
    """Falošný prechod (bez výhody) a sila podľa skutočného PF, zlúčené cez rodiny a počty obchodov."""
    out = ["## Súhrn: falošný prechod a sila", "",
           "| skupina | prechod do 🟡 | falošné zamietnutie |", "|---|---|---|"]
    grp = collections.defaultdict(list)
    for r in rows:
        if "steps" not in r:
            continue
        kind, fam, pf, n, mk = r["scenario"].split("-")
        label = f"{kind} {pf} n={n[1:]}" if kind in ("null", "stable") else f"{kind} {pf}"
        grp[label].append(r)
    for label in sorted(grp, key=lambda s: (s.split()[0] != "null", s)):
        rs = grp[label]
        k = sum(bool(r.get("passed_all")) for r in rs)
        p, lo, hi = wilson(k, len(rs))
        fn = "—" if label.startswith("null") or " pf1.00" in label else f"{(1 - p) * 100:.1f} % ({(1 - hi) * 100:.1f}–{(1 - lo) * 100:.1f})"
        out.append(f"| {label} | {_f(k, len(rs))} | {fn} |")
    return out


def _optimizer(rows: list[dict[str, Any]]) -> list[str]:
    from .optaudit import CHECKPOINTS, seed_dispersion

    s = [r for r in rows if r.get("kind") == "search"]
    if not s:
        return []
    disp = seed_dispersion(s)
    out = ["## Časť 1: optimalizátor (jedno trénovacie okno, PF 1,50, 600 obchodov)", "",
           "| tvar | rozpočet | BEST v oblasti | PLATEAU v oblasti | medián g BEST / PLATEAU | rozptyl seedov (RMS) | čas (s) |",
           "|---|---|---|---|---|---|---|"]
    by = collections.defaultdict(list)
    for r in s:
        by[(r["scenario"].split("-")[0], r["budget"])].append(r)
    for (shape, b) in sorted(by):
        rs = [r for r in by[(shape, b)] if r.get("found")]
        d = [v for (sid, _w, bb), v in disp.items() if sid.startswith(shape + "-") and bb == b and v == v]
        out.append(f"| {shape} | {b} | {_f(sum(r['best_g'] >= 0.9 for r in rs), len(rs))} | "
                   f"{_f(sum(r['plateau_g'] >= 0.9 for r in rs), len(rs))} | "
                   f"{_med([r['best_g'] for r in rs])} / {_med([r['plateau_g'] for r in rs])} | "
                   f"{(statistics.mean(d) if d else float('nan')):.3f} | {_med([r['seconds'] for r in rs], '{:.1f}')} |")
    out += ["", "### Konvergencia: medián g priebežne najlepšej epochy (rozpočet 1 000)", "",
            "| tvar | " + " | ".join(str(c) for c in CHECKPOINTS) + " |", "|" + "---|" * (len(CHECKPOINTS) + 1)]
    for shape in sorted({k[0] for k in by}):
        rs = [r for r in by.get((shape, 1000), []) if r.get("found")]
        cells = []
        for c in CHECKPOINTS:
            v = [r["convergence"].get(str(c), r["convergence"].get(c)) for r in rs]
            v = [x for x in v if x is not None]
            cells.append(f"{statistics.median(v):.3f}" if v else "—")
        out.append(f"| {shape} | " + " | ".join(cells) + " |")
    return out


def _folds(rows: list[dict[str, Any]]) -> list[str]:
    w = [r for r in rows if r.get("kind") == "wf" and r.get("mode") in ("prod", "fixed75")]
    if not w:
        return []
    out = ["## Časť 1: počet kúskov WF pri rovnakej výhode (PF 1,50, 175 obchodov za rok L)", "",
           "| trh | kúskov | režim | epoch/kúsok | WF prešiel | stabilita prešla | PF OOS prešlo | medián skokov | priemer g víťazov |",
           "|---|---|---|---|---|---|---|---|---|"]
    by = collections.defaultdict(list)
    for r in w:
        by[(r["scenario"].split("-")[-1], r["mode"])].append(r)
    for (mk, mode), rs in sorted(by.items(), key=lambda kv: (kv[1][0]["folds"], kv[0][1])):
        gs = [g for r in rs for g in r["true_g"] if g is not None]
        out.append(f"| {mk} | {rs[0]['folds']} | {mode} | {rs[0]['epochs_per_fold']} | "
                   f"{_f(sum(bool(r['passed']) for r in rs), len(rs))} | {_f(sum(bool(r['stable_ok']) for r in rs), len(rs))} | "
                   f"{_f(sum(bool(r['pf_ok']) for r in rs), len(rs))} | {statistics.median(r['jumps'] for r in rs):.0f} | "
                   f"{statistics.mean(gs):.3f} |")
    return out


def _stability(rows: list[dict[str, Any]]) -> list[str]:
    w = [r for r in rows if r.get("kind") == "wf" and r.get("mode") == "stab"]
    if not w:
        return []
    out = ["## Časť 2: ukazovatele stability (MNQ, PF 1,50, 600 obchodov)", "",
           "| výhoda | stabilita (pravidlo) | po inom seede | pri 1 000 epochách | medián výkonnostného pomeru susedných kúskov | min pomer < 0,85 | medián RMS vzdialenosti víťazov | priemer g víťazov |",
           "|---|---|---|---|---|---|---|---|"]
    by = collections.defaultdict(list)
    for r in w:
        by[r["scenario"].split("-")[0]].append(r)
    for kind, rs in sorted(by.items()):
        pr = [r["perf_ratio_med"] for r in rs if r.get("perf_ratio_med") is not None]
        low = sum(1 for r in rs if r.get("perf_ratio_min") is not None and r["perf_ratio_min"] < 0.85)
        ds = [d for r in rs for d in r["dist"]]
        gs = [g for r in rs for g in r["true_g"] if g is not None]
        out.append(f"| {kind} | {_f(sum(bool(r['stable_ok']) for r in rs), len(rs))} | "
                   f"{_f(sum(bool(r.get('seed_stable_ok')) for r in rs), len(rs))} | "
                   f"{_f(sum(bool(r.get('budget1000_stable_ok')) for r in rs), len(rs))} | "
                   f"{statistics.median(pr):.3f} | {_f(low, len(rs))} | {statistics.median(ds):.3f} | {statistics.mean(gs):.3f} |")
    return out


#: experimentálne pravidlá stability (len na porovnanie, nie návrh prahov)
ALT1 = (0.85, 0.70)      # výkonnostný pomer: medián ≥ 0,85 a minimum ≥ 0,70 (ako brána plató V2)
ALT2 = 0.30              # medián Jaccardu robustných oblastí susedných kúskov


def _alt1(r: dict[str, Any]) -> bool:
    return r.get("perf_ratio_med") is not None and r["perf_ratio_med"] >= ALT1[0] and r["perf_ratio_min"] >= ALT1[1]


def _alt2(r: dict[str, Any]) -> bool:
    return r.get("region_jaccard_med") is not None and r["region_jaccard_med"] >= ALT2


def _med(xs: Iterable[Any], fmt: str = "{:.3f}") -> str:
    v = [x for x in xs if x is not None and x == x]
    return fmt.format(statistics.median(v)) if v else "—"


def _calibration_table(cal: dict[str, Any]) -> list[str]:
    out = ["### Skutočná sila po scenároch (nezávislá vzorka, 95 % CI po svetoch)", "",
           "| scenár | cieľ (čistý) | čistý PF L | hrubý PF L | čistý PF B | hrubý PF B | obchodov vzorky L |",
           "|---|---|---|---|---|---|---|"]

    def cell(v: dict[str, Any], key: str, ci: str) -> str:
        if not v or key not in v:
            return "—"
        return f"{v[key]:.3f} ({v[ci][0]:.3f}–{v[ci][1]:.3f})"

    for k in sorted(cal):
        v = cal[k]
        tl, tb = v.get("verify_L") or {}, v.get("verify_B") or {}
        tgt = v["scenario"].get("pf")
        out.append(f"| {k} | {'—' if tgt is None else f'{tgt:.2f}'} | {cell(tl, 'pf', 'ci95')} | "
                   f"{cell(tl, 'pf_gross', 'ci95_gross')} | {cell(tb, 'pf', 'ci95')} | {cell(tb, 'pf_gross', 'ci95_gross')} | "
                   f"{tl.get('trades', '—')} |")
    return out


def _failures(errs: list[dict[str, Any]]) -> list[str]:
    out = ["## Technické zlyhania (evidované zvlášť, nie sú to zamietnutia)", ""]
    if not errs:
        return out + ["Žiadne.", ""]
    by = collections.Counter((r.get("job_kind"), r["scenario"], r["error"].splitlines()[-1][:120]) for r in errs)
    out += ["| úloha | scenár | chyba | počet |", "|---|---|---|---|"]
    out += [f"| {k} | {sc} | {e} | {n} |" for (k, sc, e), n in by.most_common()]
    return out + [""]


def _null_summary(pipe: list[dict[str, Any]]) -> list[str]:
    out = ["## Falošný prechod: nulová hrubá aj nulová čistá výhoda", "",
           "| svet | definícia | 🟡 | krok 4 prešiel | krok 6 prešiel (marginálne) |", "|---|---|---|---|---|"]
    for label, pred, desc in (
            ("bez hrubej výhody", lambda sid: sid.startswith("null-"), "A = 0; čistý PF ≈ 0,85–0,93 (po nákladoch)"),
            ("bez čistej výhody", lambda sid: sid.startswith("stable-") and "-pf1.00-" in sid,
             "čistý PF optima 1,00 (hrubý ~1,08–1,2)")):
        rs = [r for r in pipe if "steps" in r and pred(r["scenario"])]
        k6 = [r for r in rs if "k6" in r["steps"]]
        out.append(f"| {label} | {desc} | {_f(sum(bool(r.get('passed_all')) for r in rs), len(rs))} | "
                   f"{_f(sum(_passed(r, 'k4') for r in rs), len(rs))} | {_f(sum(_passed(r, 'k6') for r in k6), len(k6))} |")
    return out


def _plateau_exp(rows: list[dict[str, Any]]) -> list[str]:
    p = [r for r in rows if r.get("kind") == "plateau"]
    if not p:
        return []
    out = ["## Bod 4: brána plató podľa tvaru výhody a prekryvu obchodov susedov (PF 1,50, 600 obchodov)", "",
           "Brána V2 (medián susedov ≥ 0,85 × stred, minimum ≥ 0,70 × stred) na **skutočnom optime** a na **kandidátovi "
           "kroku 4**. Správne správanie: široké plató a široký vrch prejsť, izolované maximá a svet bez výhody zastaviť.", "",
           "| tvar | prekryv (cieľ) | Jaccard suseda (namerané) | plató na optime | plató na kandidátovi | kandidát v oblasti (g ≥ 0,9) | krok 4 prešiel | medián pomeru susedov (kandidát) |",
           "|---|---|---|---|---|---|---|---|"]
    by = collections.defaultdict(list)
    for r in p:
        sid = r["scenario"]
        ov = sid.split("-j")[1] if "-j" in sid else "pôvodný"
        by[(sid.split("-")[0], ov)].append(r)
    for (kind, ov), rs in sorted(by.items(), key=lambda kv: (kv[0][0], kv[0][1] != "pôvodný", kv[0][1])):
        c = [r for r in rs if "cand" in r]
        out.append(f"| {kind} | {ov} | {_med([r['jaccard_1step'] for r in rs], '{:.2f}')} | "
                   f"{_f(sum(bool(r['opt']['passed']) for r in rs), len(rs))} | "
                   f"{_f(sum(bool(r['cand']['passed']) for r in c), len(c))} | "
                   f"{_f(sum((r.get('cand_true_g') or 0) >= 0.9 for r in c), len(c)) if kind != 'null' else '—'} | "
                   f"{_f(sum(bool(r.get('k4_passed')) for r in c), len(c))} | {_med([r['cand']['median_ratio'] for r in c])} |")
    return out


def _stab2(rows: list[dict[str, Any]]) -> list[str]:
    st = [r for r in rows if r.get("kind") == "stab2" and r.get("mode") is None]
    if not st:
        return []
    out = ["## Body 6 a 8: kritérium stability pri rovnakej šírke vrchu (MNQ, PF 1,50, 600 obchodov, 4 kúsky)", "",
           f"Alternatívy (experimentálne): A1 výkonnostný pomer (medián ≥ {ALT1[0]}, minimum ≥ {ALT1[1]}); "
           f"A2 prekryv robustných oblastí (medián Jaccardu horných 20 % ≥ {ALT2}). Každý svet dvomi seedmi optimalizátora.",
           "", "| výhoda | šírka σ | WF prešiel | stabilita (pravidlo) | PF OOS | WFE | kladné kúsky | rovnaké rozhodnutie stability pri 2 seedoch | medián skokov | medián RMS posunu víťazov | priemer g víťazov | A1 | A2 | medián Jaccardu oblastí |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    by = collections.defaultdict(list)
    for r in st:
        sid = r["scenario"]
        w = sid.split("-w")[1].split("-")[0] if "-w" in sid else "—"
        by[(sid.split("-")[0], w)].append(r)
    for (kind, w), rs in sorted(by.items()):
        pairs = collections.defaultdict(list)
        for r in rs:
            pairs[r["seed"]].append(bool(r["stable_ok"]))
        same = [len(set(v)) == 1 for v in pairs.values() if len(v) == 2]
        gs = [g for r in rs for g in r["true_g"] if g is not None]
        n = len(rs)
        out.append(f"| {kind} | {w} | {_f(sum(bool(r['passed']) for r in rs), n)} | {_f(sum(bool(r['stable_ok']) for r in rs), n)} | "
                   f"{_f(sum(bool(r['pf_ok']) for r in rs), n)} | {_f(sum(bool(r['wfe_ok']) for r in rs), n)} | "
                   f"{_f(sum(bool(r['positive_ok']) for r in rs), n)} | {_f(sum(same), len(same))} | "
                   f"{_med([r['jumps'] for r in rs], '{:.0f}')} | {_med([d for r in rs for d in r['dist']])} | "
                   f"{(statistics.mean(gs) if gs else float('nan')):.3f} | {_f(sum(_alt1(r) for r in rs), n)} | "
                   f"{_f(sum(_alt2(r) for r in rs), n)} | {_med([r['region_jaccard_med'] for r in rs], '{:.2f}')} |")
    # ktoré parametre skáču
    cnt = collections.Counter(p for r in st if r["scenario"].startswith("stable") for p in r.get("jump_params") or [])
    if cnt:
        out += ["", "Skoky pri stabilnej výhode podľa parametra (počet behov so skokom): "
                + ", ".join(f"{k} {v}" for k, v in cnt.most_common())]
    return out


def _folds2(rows: list[dict[str, Any]]) -> list[str]:
    st = [r for r in rows if r.get("kind") == "stab2" and r.get("mode") in ("prod", "fixed75")]
    if not st:
        return []
    out = ["## Bod 7: počet kúskov WF na tých istých dátach (MNQ L, učenie 18 mesiacov, stabilná výhoda PF 1,50)", "",
           "Rovnaké svety, rovnaký celkový OOS; mení sa len dĺžka kúsku (6 / 3 / 2 / 1 mesiac). Zamietnutia rozložené "
           "podľa kritérií (každé kritérium samostatne, nie podmienene).", "",
           "| šírka σ | obchodov L | kúsok (mes.) | kúskov | režim | epoch/kúsok | OOS obchodov/kúsok | WF prešiel | PF OOS ok | WFE ok | kladné kúsky ok | stabilita ok | priemer g víťazov | A1 | A2 |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    by = collections.defaultdict(list)
    for r in st:
        sid = r["scenario"]
        w = sid.split("-w")[1].split("-")[0]
        n = sid.split("-n")[1].split("-")[0]
        by[(w, int(n), -r["chunk"], r["mode"])].append(r)
    for (w, n, ch, mode), rs in sorted(by.items()):
        gs = [g for r in rs for g in r["true_g"] if g is not None]
        k = len(rs)
        out.append(f"| {w} | {n} | {-ch} | {rs[0]['folds']} | {mode} | {rs[0]['epochs_per_fold']} | "
                   f"{_med([r['oos_trades_fold_median'] for r in rs], '{:.0f}')} | {_f(sum(bool(r['passed']) for r in rs), k)} | "
                   f"{_f(sum(bool(r['pf_ok']) for r in rs), k)} | {_f(sum(bool(r['wfe_ok']) for r in rs), k)} | "
                   f"{_f(sum(bool(r['positive_ok']) for r in rs), k)} | {_f(sum(bool(r['stable_ok']) for r in rs), k)} | "
                   f"{(statistics.mean(gs) if gs else float('nan')):.3f} | {_f(sum(_alt1(r) for r in rs), k)} | "
                   f"{_f(sum(_alt2(r) for r in rs), k)} |")
    return out


def _t2(rows: list[dict[str, Any]]) -> list[str]:
    t = [r for r in rows if r.get("kind") == "t2"]
    if not t:
        return []
    out = ["## Bod 9: T2 — rýchly model proti plnému emulátoru (MNQ, fill v2, rovnaké svety a seedy)", "",
           "„rýchly“ = náklad 0,05 R ako v kalibrácii; „rýchly (náklad v2)“ = rovnaký svet a A, náklad zmeraný v emulátore. "
           "Zhoda = rovnaké rozhodnutie kroku (prešiel / neprešiel), krok meraný na vlastnom kandidátovi.", "",
           "| scenár | obchody optima emu / rýchly | PF optima emu / rýchly | náklad emu (R) | krok | zhoda rýchly–emu | zhoda rýchly (náklad v2)–emu | len rýchly prešiel | len emu prešiel |",
           "|---|---|---|---|---|---|---|---|---|"]
    by = collections.defaultdict(list)
    for r in t:
        by[r["scenario"]].append(r)
    for sid, rs in sorted(by.items()):
        o = [r["opt"] for r in rs]
        head = (f"| {sid} | {_med([x['trades_emu'] for x in o], '{:.0f}')} / {_med([x['trades_fast'] for x in o], '{:.0f}')} | "
                f"{_med([x['pf_emu'] for x in o])} / {_med([x['pf_fast'] for x in o])} | {_med([x['cost_r_emu'] for x in o])} |")
        for i, k in enumerate(ORDER + ("all",)):
            def dec(rec: dict[str, Any]) -> bool:
                return bool(rec.get("passed_all")) if k == "all" else _passed(rec, k)

            pr = [r for r in rs if (k == "all" or (k in r["fast"]["steps"] and k in r["emu"]["steps"]))]
            agree = sum(dec(r["fast"]) == dec(r["emu"]) for r in pr)
            pc = [r for r in pr if "fast_cost" in r]
            agree_c = sum(dec(r["fast_cost"]) == dec(r["emu"]) for r in pc)
            only_f = sum(dec(r["fast"]) and not dec(r["emu"]) for r in pr)
            only_e = sum(dec(r["emu"]) and not dec(r["fast"]) for r in pr)
            name = "🟡 (celá cesta)" if k == "all" else NAMES[k]
            lead = head if i == 0 else "| | | | |"
            out.append(f"{lead} {name} | {_f(agree, len(pr))} | {_f(agree_c, len(pc))} | {only_f} | {only_e} |")
    return out


def write_report(stage: str) -> str:
    from tradebot.core.paths import CALIBRATION_WORK

    if stage == "e1":
        raise SystemExit("e1: report robí docs/audity/2026-12-14-alternativy-smernice/12_e1_report.py")
    if stage == "e2":
        raise SystemExit("e2: report robí docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py")
    own = {"e2rt": "23_e2rt_report.py", "e1h": "27_e1h_report.py", "e1r": "30_e1r_report.py", "e3": "38_e3_report.py",
           "e5": "43_e5_report.py", "e5c": "43_e5_report.py"}
    if stage in own:
        raise SystemExit(f"{stage}: report robí docs/audity/2026-12-14-alternativy-smernice/{own[stage]}")
    d = Path(CALIBRATION_WORK) / stage
    rows = _load(d / "runs.jsonl")
    cal = json.loads((d / "calibration.json").read_text(encoding="utf-8")) if (d / "calibration.json").exists() else {}
    if stage == "confirm_alt":
        from .report_confirm import confirm_report

        text = confirm_report(stage, rows, d)
        (d / "report.md").write_text(text, encoding="utf-8")
        return text
    if stage.startswith("alt"):
        from .report_alt import alt_report
        from .report_alt2 import alt2_report

        text = (alt2_report if stage == "alt2" else alt_report)(stage, rows, cal)
        (d / "report.md").write_text(text, encoding="utf-8")
        return text
    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    walls = [r["wall"] for r in ok if r.get("wall")]
    lines = [f"# Kalibrácia smernice — {stage}", "",
             f"Behov: {len(ok)} (chýb {len(errs)}), čas behu spolu {sum(walls) / 3600:.2f} h jadra, "
             f"medián {statistics.median(walls) if walls else 0:.1f} s.", ""]
    lines += _failures(errs)
    cal_bad = [(k, v) for k, v in cal.items() if v["scenario"].get("pf") and v.get("verify_L")
               and not (v["verify_L"]["ci95"][0] <= v["scenario"]["pf"] <= v["verify_L"]["ci95"][1])]
    lines += ["## Overenie sily zasadenej výhody", "",
              f"Scenárov {len(cal)}; cieľový PF mimo 95 % CI nezávislej vzorky: {len(cal_bad)}.", ""]
    for k, v in cal_bad[:15]:
        lines.append(f"- {k}: cieľ {v['scenario']['pf']:.2f}, overené {v['verify_L']['pf']:.3f} "
                     f"({v['verify_L']['ci95'][0]:.3f}–{v['verify_L']['ci95'][1]:.3f})")
    lines += [""] + _calibration_table(cal)
    pipe = [r for r in ok if r.get("job_kind") == "pipeline"]
    lines += [""] + _null_summary(pipe) + [""] + _summary_rates(pipe) + [""] + _pipeline(pipe, cal) + [""] \
        + _plateau_exp(ok) + [""] + _stab2(ok) + [""] + _folds2(ok) + [""] + _t2(ok) + [""] + _optimizer(ok) + [""] \
        + _folds(ok) + [""] + _stability(ok)
    text = "\n".join(lines) + "\n"
    (d / "report.md").write_text(text, encoding="utf-8")
    return text
