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
           "Skutočný PF = čistý PF optima po nákladoch na nezávislej vzorke (60 svetov), 95 % CI. "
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
                   f"{statistics.median(r['best_g'] for r in rs):.3f} / {statistics.median(r['plateau_g'] for r in rs):.3f} | "
                   f"{statistics.mean(d):.3f} | {statistics.median(r['seconds'] for r in rs):.1f} |")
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


def write_report(stage: str) -> str:
    from tradebot.core.paths import CALIBRATION_WORK

    d = Path(CALIBRATION_WORK) / stage
    rows = _load(d / "runs.jsonl")
    cal = json.loads((d / "calibration.json").read_text(encoding="utf-8")) if (d / "calibration.json").exists() else {}
    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    walls = [r["wall"] for r in ok if r.get("wall")]
    lines = [f"# Kalibrácia smernice — {stage}", "",
             f"Behov: {len(ok)} (chýb {len(errs)}), čas behu spolu {sum(walls) / 3600:.2f} h jadra, "
             f"medián {statistics.median(walls) if walls else 0:.1f} s.", ""]
    if errs:
        lines += ["Chyby (prvé 5):", ""] + [f"- {r['scenario']}: {r['error']}" for r in errs[:5]] + [""]
    cal_bad = [(k, v) for k, v in cal.items() if v["scenario"].get("pf") and v.get("verify_L")
               and not (v["verify_L"]["ci95"][0] <= v["scenario"]["pf"] <= v["verify_L"]["ci95"][1])]
    lines += ["## Overenie sily zasadenej výhody", "",
              f"Scenárov {len(cal)}; cieľový PF mimo 95 % CI nezávislej vzorky: {len(cal_bad)}.", ""]
    for k, v in cal_bad[:15]:
        lines.append(f"- {k}: cieľ {v['scenario']['pf']:.2f}, overené {v['verify_L']['pf']:.3f} "
                     f"({v['verify_L']['ci95'][0]:.3f}–{v['verify_L']['ci95'][1]:.3f})")
    pipe = [r for r in ok if r.get("job_kind") == "pipeline"]
    lines += [""] + _summary_rates(pipe) + [""] + _pipeline(pipe, cal) + [""] + _optimizer(ok) + [""] + _folds(ok) \
        + [""] + _stability(ok)
    text = "\n".join(lines) + "\n"
    (d / "report.md").write_text(text, encoding="utf-8")
    return text
