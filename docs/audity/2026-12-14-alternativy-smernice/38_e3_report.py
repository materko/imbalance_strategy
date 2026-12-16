"""Tabuľky E3-A a E3-B (metodika 37_METODIKA_E3AB.md) z `calibration_work/e3/runs.jsonl` → 38_E3_report.md
a 38_E3_cells.json.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/38_e3_report.py
"""

from __future__ import annotations

import importlib.util
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tester.calibration import e3  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)

WORK = Path(CALIBRATION_WORK) / "e3"
OUT = HERE / "38_E3_report.md"
CELLS = HERE / "38_E3_cells.json"
TARGETS = (0.5, 0.6, 0.7, 0.8, 0.9)
BOOT = 1_000
E2_K, E2_N = 781, 1600                       # 🟡 K8 · diag v bunkách T 1,50 E2 (platnosť)
EQUIV = 0.10                                 # zhoda s E2: 95 % Newcombe interval rozdielu celý v (−10; +10) b. b.
EDGE_MIN = 1.10                              # hranica ekonomicky dostatočnej výhody (vault_pf_min)
FREQ = {"1 mesačne": 12, "2 mesačne": 24, "1 týždenne": 52, "2 týždenne": 104, "1 denne": 252, "2 denne": 504,
        "5 denne": 1260, "10 denne": 2520}
TFS = ("2m", "3m", "5m", "10m", "15m", "20m", "30m", "45m", "1h", "2h", "3h", "4h")
TF_MIN = {"1m": 1, "2m": 2, "3m": 3, "5m": 5, "10m": 10, "15m": 15, "20m": 20, "30m": 30, "45m": 45, "1h": 60,
          "2h": 120, "3h": 180, "4h": 240, "1d": 1440}
#: (L, B) v rokoch, z register.MARKETS; trezor v kalendári trhu (MGC a ES majú trezor pred L)
MARKET_YEARS = {"MNQ": (3.41, 2.92), "MYM": (3.33, 2.92), "BTC": (3.06, 2.92), "MGC": (2.67, 3.00),
                "6E": (5.74, 3.92), "ES": (10.67, 4.57)}
WF_TRAIN_M, WF_FOLD_M = 18, 6                # MNQ: prvé učenie a OOS kúsok v mesiacoch
PROCS = {"prod": "celý proces · produkcia", "k8diag": "celý proces · K8 · diag",
         "cond": "produkčná smernica po kroku 4 (kroky 5–8 | k4)", "wf": "samotný WF · produkcia (| kandidát)",
         "wfk8": "samotný WF · K8 · diag (| kandidát)", "vault": "samotný trezor (| kandidát)",
         "nowf": "celý proces bez WF"}
CLASSES = ("výhoda preukázaná", "preukázaná absencia kladnej výhody", "preukázaná absencia ekonomicky dostatočnej výhody",
           "nedostatok vzorky", "nerozhodnuté")


def pct(x: float | None, d: int = 1) -> str:
    return rep.pct(x, d)


def f2(x: float | None, d: int = 2) -> str:
    return "—" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.{d}f}".replace(".", ",")


def med(v: list[float | None]) -> float | None:
    v = [x for x in v if x is not None and math.isfinite(x)]
    return float(statistics.median(v)) if v else None


# ---------------------------------------------------------------- rozhodnutia a klasifikácia jedného sveta

def decide(r: dict[str, Any]) -> dict[str, Any]:
    d = rep.decisions(r)
    d["ex"] = r.get("e3") or {}
    st = r.get("steps") or {}
    d["k8status"] = (st.get("k8") or {}).get("status")
    d["k9d"] = st.get("k9") or {}
    d["cls"], d["why"], d["step"] = classify(d)
    return d


def classify(d: dict[str, Any]) -> tuple[str, list[str], str | None]:
    """Štyri stavy (37 § 6): zamietajúci krok = prvý neúspešný v poradí 4 → 5 → 6 → 9 → 8; minimum vzorky sa hodnotí
    pre ten krok; interval PF z dát, ktoré krok čítal (L pri 4–6/9, B pri 8). Dôvody sa evidujú zvlášť."""
    ex = d["ex"]
    if d["prod"]:
        return "výhoda preukázaná", [], None
    why: list[str] = []
    if not d["has"]:
        return "nedostatok vzorky", ["krok 4: hľadanie bez víťaza (≥ 50 obchodov v okne)"], "k4"
    if not d["k4"]:
        step = "k4"
        if not ex.get("years_ok_L"):
            why.append("krok 4: obchody za rok na L < 50")
        if not ex.get("k4_pf_ok"):
            why.append("krok 4: PF na L < 1,25")
        if not ex.get("k4_years_positive"):
            why.append("krok 4: rokov L s PF > 1 < 2/3")
        sample_ok = bool(ex.get("years_ok_L"))
    elif not d["k5"]:
        step, sample_ok = "k5", bool(ex.get("years_ok_L"))
        why.append("robustnosť (plató)")
    elif not d["k6p"]:
        step, sample_ok = "k6", (ex.get("wf_oos_min") or 0) >= e3.WF_FOLD_MIN
        why.append("stabilita WF")
    elif not d["k9"]:
        step, sample_ok = "k9", bool(ex.get("years_ok_L"))
        k9 = d["k9d"]
        if not k9.get("fee2", True):
            why.append("náklady (dvojitý poplatok)")
        if not k9.get("delay", True):
            why.append("prevádzkové riziko (oneskorenie)")
        if not k9.get("atr", True):
            why.append("robustnosť (režim volatility)")
    else:
        step, sample_ok = "k8", d["k8status"] != "⏳"
        why.append("trezor: vzorka < 150" if d["k8status"] == "⏳" else "trezor: štatistika / PF / roky")
    if not sample_ok:
        return "nedostatok vzorky", why + ["vzorka pod minimom zamietajúceho kroku"], step
    ci = ex.get("pf_ci_B") if step == "k8" else ex.get("pf_ci_L")
    hi = (ci or [None, None])[1]
    if hi is not None and hi <= 1.00:
        return "preukázaná absencia kladnej výhody", why, step
    if hi is not None and hi <= EDGE_MIN:
        return "preukázaná absencia ekonomicky dostatočnej výhody", why, step
    return "nerozhodnuté", why, step


def flags(d: dict[str, Any], proc: str) -> bool | None:
    """Úspech procesu; None = svet do menovateľa nepatrí (podmienené procesy)."""
    if proc in ("prod", "k8diag", "nowf"):
        return bool(d[proc])
    if proc == "cond":
        return (d["k5"] and d["k6p"] and d["k9"] and d["k8"]) if d["k4"] else None
    if proc == "wf":
        return d["k6p"] if d["has"] else None
    if proc == "wfk8":
        return d["k6k"] if d["has"] else None
    if proc == "vault":
        return d["k8"] if d["has"] else None
    raise ValueError(proc)


# ---------------------------------------------------------------- N* (cieľová sila)

def iso(y: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Izotonická (neklesajúca) regresia PAVA s váhami."""
    yy, ww, n = list(y), list(w), [1] * len(y)
    i = 0
    while i < len(yy) - 1:
        if yy[i] > yy[i + 1]:
            tw = ww[i] + ww[i + 1]
            yy[i] = (yy[i] * ww[i] + yy[i + 1] * ww[i + 1]) / tw if tw else yy[i]
            ww[i] = tw
            n[i] += n[i + 1]
            del yy[i + 1], ww[i + 1], n[i + 1]
            i = max(i - 1, 0)
        else:
            i += 1
    return np.repeat(yy, n)


def n_star(ks: list[int], ns: list[int], target: float, grid: tuple[int, ...]) -> int | None:
    y = np.array([k / n if n else 0.0 for k, n in zip(ks, ns)])
    fit = iso(y, np.array(ns, dtype=float))
    for i, v in enumerate(fit):
        if v >= target:
            return grid[i]
    return None


def confirmed(ks: list[int], ns: list[int], target: float, grid: tuple[int, ...]) -> int | None:
    """Najmenšie N, od ktorého je dolná CP 95 % (jednotlivo, nie simultánne) ≥ cieľ pri tomto aj všetkých väčších N."""
    ok = [n > 0 and rep.cp(k, n)[0] >= target for k, n in zip(ks, ns)]
    for i in range(len(ok)):
        if all(ok[i:]):
            return grid[i]
    return None


def main() -> None:
    rep.WORK = WORK
    rows, meta = rep.load()
    plan = e3.plan()
    keys = {j["key"] for j in plan}
    extra = [r for r in rows if r.get("key") not in keys]
    rows = [r for r in rows if r.get("key") in keys]
    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    missing = len(plan) - len(rows)
    inputs_ok = len({json.dumps(r.get("inputs"), sort_keys=True) for r in rows}) <= 1
    max_err = len(plan) // 1000
    run_ok = bool(meta.get("isolation_ok")) and not meta.get("interrupted_last") and missing + len(errs) <= max_err \
        and bool(meta.get("rows_code_ok")) and inputs_ok and not extra
    C: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for r in ok:
        C[(r["part"], r["market"], r["n_target"], r["pf_target"])].append(decide(r))
    A = lambda n, pf: C.get(("A", "MNQ", n, pf), [])  # noqa: E731
    out: dict[str, Any] = {"run_ok": run_ok, "cells": {}, "nstar": {}, "protect": {}, "cls": {}}
    L: list[str] = []
    w = L.append
    w("# 38 — E3-A a E3-B: sila a ochrana podľa počtu obchodov, PF a trhu (výstup 38_e3_report.py)")
    w("")
    w("*Generované z `calibration_work/e3/runs.jsonl`; metodika [37_METODIKA_E3AB.md](37_METODIKA_E3AB.md). Podiely v %, "
      "intervaly Clopper–Pearson 95 %, MCSE = √(p(1 − p)/n) v b. b. **Primárne výsledky sú podľa cieľového N** (obchody "
      "optima na L, návrhová premenná); mapa podľa skutočného N kandidáta (§ 3b) je len diagnostická.*")
    w("")

    # ---- § 1 beh a platnosť
    w("## 1. Beh a platnosť")
    w("")
    w(f"- plán {len(plan)} svetov; unikátnych {len(rows)}, trvalých chýb {len(errs)}, chýbajúcich {missing} (spolu "
      f"povolené ≤ {max_err}), mimo plánu {len(extra)}; izolácia {meta.get('isolation_ok')}, jeden odtlačok "
      f"{meta.get('rows_code_ok')}, jedny vstupy {inputs_ok}, čas {meta.get('seconds', 0) / 3600:.1f} h → "
      f"{'**úplný a izolovaný**' if run_ok else '**NEÚPLNÝ alebo NEIZOLOVANÝ**'}")
    ref = A(1000, 1.50)
    k = sum(d["k8diag"] for d in ref)
    dd, lo, hi = rep.indep(k, len(ref), E2_K, E2_N) if ref else (math.nan,) * 3
    valid = bool(ref) and lo > -EQUIV and hi < EQUIV
    w(f"- **zhoda s E2** (N 1 000, PF 1,50, MNQ = svet r150, {len(ref)} svetov): 🟡 K8 · diag {rep.ci_s(k, len(ref))} "
      f"proti E2 {rep.ci_s(E2_K, E2_N)}; d = {pct(dd)} b. b. (95 % Newcombe {pct(lo)} až {pct(hi)}) → "
      f"{'**platné**' if valid else '**NEPLATNÉ**'} (interval celý v ± 10 b. b.)")
    cal_p = WORK / "calibration.json"
    bad_cal: list[str] = []
    if cal_p.exists():
        for v in json.loads(cal_p.read_text(encoding="utf-8")).values():
            s = v.get("scenario") or {}
            for x in ("verify_L", "verify_B"):
                if s.get("pf") and abs((v.get(x) or {}).get("pf", 0) - s["pf"]) > 0.02:
                    bad_cal.append(f"{s.get('id')} {x} {v[x]['pf']:.3f}")
    cal_ok = cal_p.exists() and not bad_cal
    w(f"- **kalibrácia PF optima** (nezávislá vzorka 10⁶ obchodov, L aj B): "
      f"{'v tolerancii 0,02' if cal_ok else ('MIMO: ' + '; '.join(bad_cal[:8]) if bad_cal else 'chýba calibration.json')}")
    opt_bad = []
    for key, ds in C.items():
        o = [r for r in (d.get("optB") for d in ds) if r is not None]
        if o and abs(statistics.median(o) - key[3]) > 0.03:
            opt_bad.append(f"{key[1]} N {key[2]} PF {key[3]:.2f}: {statistics.median(o):.3f}")
    w(f"- **populačný PF optima v B na svetoch behu** (medián po bunkách proti cieľu, tolerancia 0,03): "
      f"{'v tolerancii' if not opt_bad else 'MIMO: ' + '; '.join(opt_bad[:8])}")
    out["valid"] = {"e2": valid, "calibration_ok": cal_ok, "opt_ok": not opt_bad}
    w(f"- **mapy sa vykladajú {'ako dôkaz' if run_ok and valid and cal_ok and not opt_bad else 'len orientačne (platnosť nesplnená)'}**")
    w("")

    # ---- § 2 počty a pravda
    w("## 2. Počty obchodov a pravda po bunkách (mediány svetov s kandidátom)")
    w("")
    w("| časť | trh | N cieľ | PF cieľ / overený PF optima v B | svetov | s kandidátom | obchodov L | IS (1. učenie) | "
      "WF OOS (min kúsok) | trezor | L + B | n_eff L / B | dní L / B | mesiacov L / B | obchodov/rok L / B | "
      "PF kandidáta populačne L / B | realizovane L / B |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for key in sorted(C, key=lambda k: (k[0], k[1], k[2], k[3])):
        part, mk, n, pf = key
        ds = C[key]
        hv = [d for d in ds if d["has"]]
        g = lambda f: med([f(d) for d in hv])  # noqa: E731
        row = {"n": len(ds), "has": len(hv), "nL": g(lambda d: (d["ex"].get("L") or {}).get("n")),
               "nB": g(lambda d: (d["ex"].get("B") or {}).get("n")),
               "tot": g(lambda d: ((d["ex"].get("L") or {}).get("n") or 0) + ((d["ex"].get("B") or {}).get("n") or 0)),
               "is": g(lambda d: d["ex"].get("is_first_train")), "oos": g(lambda d: d["ex"].get("wf_oos")),
               "oos_min": g(lambda d: d["ex"].get("wf_oos_min")), "neffL": g(lambda d: d["ex"].get("neff_L")),
               "neffB": g(lambda d: d["ex"].get("neff_B")), "dL": g(lambda d: (d["ex"].get("L") or {}).get("days")),
               "dB": g(lambda d: (d["ex"].get("B") or {}).get("days")),
               "mL": g(lambda d: (d["ex"].get("L") or {}).get("months")),
               "mB": g(lambda d: (d["ex"].get("B") or {}).get("months")),
               "yL": g(lambda d: (d["ex"].get("L") or {}).get("per_year")),
               "yB": g(lambda d: (d["ex"].get("B") or {}).get("per_year")),
               "pL": g(lambda d: d["pfL"]), "pB": g(lambda d: d["pfB"]), "optB": med([d["optB"] for d in ds]),
               "rL": g(lambda d: d["real"].get("L")), "rB": g(lambda d: d["real"].get("B"))}
        out["cells"][f"{part}|{mk}|{n}|{pf:.2f}"] = row
        w(f"| {part} | {mk} | {n} | {f2(pf)} / {f2(row['optB'], 3)} | {len(ds)} | {len(hv)} | {f2(row['nL'], 0)} | "
          f"{f2(row['is'], 0)} | {f2(row['oos'], 0)} ({f2(row['oos_min'], 0)}) | {f2(row['nB'], 0)} | {f2(row['tot'], 0)} | "
          f"{f2(row['neffL'], 0)} / {f2(row['neffB'], 0)} | {f2(row['dL'], 0)} / {f2(row['dB'], 0)} | "
          f"{f2(row['mL'], 0)} / {f2(row['mB'], 0)} | {f2(row['yL'], 0)} / {f2(row['yB'], 0)} | {f2(row['pL'])} / "
          f"{f2(row['pB'])} | {f2(row['rL'])} / {f2(row['rB'])} |")
    w("")

    # ---- § 3 mapy sily (cieľové N)
    w("## 3. Mapy sily podľa cieľového N (E3-A, MNQ) — primárne")
    w("")
    for proc, label in PROCS.items():
        w(f"### {label}")
        w("")
        w("| PF \\ N | " + " | ".join(str(n) for n in e3.N_GRID) + " |")
        w("|---|" + "---|" * len(e3.N_GRID))
        for pf in e3.PF_GRID[1:]:
            cells = []
            for n in e3.N_GRID:
                ds = [x for x in (flags(d, proc) for d in A(n, pf)) if x is not None]
                k, m = int(sum(ds)), len(ds)
                lo, hi = rep.cp(k, m) if m else (math.nan, math.nan)
                cells.append(f"{pct(k / m, 0)} ({pct(lo, 0)}–{pct(hi, 0)}) ±{rep.mcse(k, m)}" if m else "—")
                out["cells"].setdefault(f"A|MNQ|{n}|{pf:.2f}", {})[proc] = [k, m]
            w(f"| {f2(pf)} | " + " | ".join(cells) + " |")
        w("")

    # ---- § 3b skutočné N
    w("## 3b. Skutočný počet obchodov kandidáta (diagnostika)")
    w("")
    w("Pomer N kandidáta na L / N optima na L (cieľ). Kandidát obchoduje jednu pozíciu naraz a je to iná konfigurácia "
      "ako optimum, preto má menej obchodov.")
    w("")
    w("| N cieľ | svetov s kandidátom | medián | q25–q75 | p1 / p5 | p95 / p99 |")
    w("|---|---|---|---|---|---|")
    allr = []
    for n in e3.N_GRID:
        r = np.array([(d["ex"].get("L") or {}).get("n", 0) / n for pf in e3.PF_GRID for d in A(n, pf) if d["has"]])
        allr += r.tolist()
        if len(r):
            q = np.percentile(r, [1, 5, 25, 50, 75, 95, 99])
            out.setdefault("ratio", {})[str(n)] = q.tolist()
            w(f"| {n} | {len(r)} | {f2(q[3])} | {f2(q[2])}–{f2(q[4])} | {f2(q[0])} / {f2(q[1])} | {f2(q[5])} / {f2(q[6])} |")
    if allr:
        q = np.percentile(allr, [1, 5, 25, 50, 75, 95, 99])
        w(f"| **spolu** | {len(allr)} | {f2(q[3])} | {f2(q[2])}–{f2(q[4])} | {f2(q[0])} / {f2(q[1])} | {f2(q[5])} / {f2(q[6])} |")
    w("")
    w("**Diagnostická mapa sily (celý proces · produkcia) podľa skutočného N kandidáta na L** (svety s kandidátom, "
      "zatriedené k najbližšiemu bodu mriežky v logaritme). **Výberové skreslenie:** skutočné N je výsledok hľadania "
      "a súvisí s tým, ktorú konfiguráciu hľadanie vybralo (a teda s jej výhodou); triedenie podľa neho nie je "
      "randomizované. Mapa je len diagnostická, rozhodujú mapy § 3.")
    w("")
    w("| PF \\ skutočné N | " + " | ".join(str(n) for n in e3.N_GRID) + " |")
    w("|---|" + "---|" * len(e3.N_GRID))
    for pf in e3.PF_GRID[1:]:
        bins: dict[int, list[bool]] = defaultdict(list)
        for n in e3.N_GRID:
            for d in A(n, pf):
                na = (d["ex"].get("L") or {}).get("n")
                if d["has"] and na:
                    b = min(e3.N_GRID, key=lambda g: abs(math.log(g) - math.log(max(na, 1))))
                    bins[b].append(bool(d["prod"]))
        w(f"| {f2(pf)} | " + " | ".join(f"{pct(sum(v) / len(v), 0)} (n {len(v)})" if v else "—"
                                        for v in (bins.get(n, []) for n in e3.N_GRID)) + " |")
    w("")

    # ---- § 4 cieľové N
    w("## 4. Kedy sa dosiahne 50 / 60 / 70 / 80 / 90 % sily (E3-A, cieľové N)")
    w("")
    w(f"**Bod** = najmenšie N mriežky, pri ktorom izotonicky (neklesajúco v N) vyhladená sila ≥ cieľ. **Interval** = "
      f"2,5–97,5 % percentil bodu z bootstrapu svetov v bunkách ({BOOT} replikácií; nedosiahnutie = „> 3 000“). "
      "**MC neistota** = podiel replikácií, v ktorých sa cieľ do 3 000 nedosiahol, a medzikvartilové rozpätie bodu "
      "v replikáciách (Monte Carlo chyba z konečného počtu svetov). **Potvrdené** = najmenšie N, od ktorého je dolná CP "
      "hranica ≥ cieľ pri tomto aj všetkých väčších N (jednotlivo pri každom N, nie simultánne cez 11 N). "
      "**Neextrapoluje sa** — „nedosiahnuté“ platí pre rozsah 50–3 000.")
    w("")
    rng = np.random.default_rng([4_300_000, 38])
    for proc in PROCS:
        w(f"### {PROCS[proc]}")
        w("")
        w("| PF | " + " | ".join(f"{int(t * 100)} %: bod (interval) · MC (nedosiahn., IQR) · potvrdené" for t in TARGETS) + " |")
        w("|---|" + "---|" * len(TARGETS))
        for pf in e3.PF_GRID[1:]:
            arrs = [np.array([bool(x) for x in (flags(d, proc) for d in A(n, pf)) if x is not None]) for n in e3.N_GRID]
            ks, ns = [int(a.sum()) for a in arrs], [len(a) for a in arrs]
            boots = []                                   # jedna sada replikácií pre všetky ciele
            for _ in range(BOOT):
                boots.append([int(a[rng.integers(0, len(a), len(a))].sum()) if len(a) else 0 for a in arrs])
            cells = []
            for t in TARGETS:
                pt, cf = n_star(ks, ns, t, e3.N_GRID), confirmed(ks, ns, t, e3.N_GRID)
                bs = [n_star(kb, ns, t, e3.N_GRID) for kb in boots]
                vals = sorted(math.inf if x is None else x for x in bs)
                miss = sum(1 for x in bs if x is None) / BOOT
                q = lambda p: (None if math.isinf(vals[min(BOOT - 1, int(p * BOOT))]) else int(vals[min(BOOT - 1, int(p * BOOT))]))  # noqa: E731
                lo_b, hi_b, q25, q75 = q(0.025), q(0.975), q(0.25), q(0.75)
                out["nstar"].setdefault(proc, {}).setdefault(f"{pf:.2f}", {})[str(t)] = {
                    "point": pt, "confirmed": cf, "lo": lo_b, "hi": hi_b, "miss": miss, "q25": q25, "q75": q75}
                cells.append(f"{pt or 'nedosiahnuté'} ({lo_b or '> 3 000'}–{hi_b or '> 3 000'}) · {pct(miss, 0)} %, "
                             f"{q25 or '> 3 000'}–{q75 or '> 3 000'} · {cf or 'nepotvrdené'}")
            w(f"| {f2(pf)} | " + " | ".join(cells) + " |")
        w("")

    # ---- § 5 ochrana
    w("## 5. Ochrana pri PF 1,00 (H3c, hraničná nula)")
    w("")
    w("| N | svetov | s kandidátom | FP produkcia | FP K8 · diag | FP bez WF | FP bez trezoru | rozhodnutie produkcia / K8 |")
    w("|---|---|---|---|---|---|---|---|")
    for n in e3.N_GRID:
        ds = A(n, 1.00)
        if not ds:
            continue
        r_ = {v: int(sum(d[v] for d in ds)) for v in ("prod", "k8diag", "nowf", "novault")}
        hv = sum(d["has"] for d in ds)
        triv = hv < 0.5 * len(ds)
        out["protect"][str(n)] = {**r_, "n": len(ds), "has": hv, "trivial": triv}
        vp, vk = rep.verdict(r_["prod"], len(ds)), rep.verdict(r_["k8diag"], len(ds))
        if triv:                       # 0 FP pri < 50 % svetov s kandidátom nie je test; ≥ 1 FP sa vyhodnotí
            vp = "netestované (kandidát v < 50 % svetov)" if not r_["prod"] else vp
            vk = "netestované (kandidát v < 50 % svetov)" if not r_["k8diag"] else vk
        w(f"| {n} | {len(ds)} | {pct(hv / len(ds), 0)} % | {rep.ci_s(r_['prod'], len(ds), d=2)} | "
          f"{rep.ci_s(r_['k8diag'], len(ds), d=2)} | {rep.ci_s(r_['nowf'], len(ds), d=2)} | "
          f"{rep.ci_s(r_['novault'], len(ds), d=2)} | {vp} / {vk} |")
    w("")

    # ---- § 6 klasifikácia
    w("## 6. Klasifikácia výsledkov produkčnej cesty (37 § 6)")
    w("")
    w("| N | PF | " + " | ".join(CLASSES) + " | zamietajúci krok | najčastejšie dôvody |")
    w("|---|---|" + "---|" * len(CLASSES) + "---|---|")
    err_abs, err_n = 0, 0
    for n in e3.N_GRID:
        for pf in e3.PF_GRID:
            ds = A(n, pf)
            if not ds:
                continue
            for d in ds:                       # diagnostika: „absencia“ pri skutočnej výhode kandidáta ≥ 1,10
                if not d["step"] or not d["has"]:
                    continue
                truth = d["pfB"] if d["step"] == "k8" else d["pfL"]
                if truth is not None and truth >= EDGE_MIN:
                    err_n += 1
                    err_abs += d["cls"].startswith("preukázaná absencia")
            if pf not in (1.00, 1.10, 1.30, 1.50, 2.00):
                continue
            cnt = {c: sum(1 for d in ds if d["cls"] == c) for c in CLASSES}
            steps = defaultdict(int)
            why = defaultdict(int)
            for d in ds:
                if d["step"]:
                    steps[d["step"]] += 1
                for x in d["why"]:
                    why[x] += 1
            out["cls"][f"{n}|{pf:.2f}"] = {"counts": cnt, "steps": dict(steps), "why": dict(why)}
            top = ", ".join(f"{k2} {pct(v / len(ds), 0)} %" for k2, v in sorted(why.items(), key=lambda t: -t[1])[:3])
            stp = ", ".join(f"{k2} {pct(v / len(ds), 0)} %" for k2, v in sorted(steps.items(), key=lambda t: -t[1]))
            w(f"| {n} | {f2(pf)} | " + " | ".join(pct(cnt[c] / len(ds), 0) for c in CLASSES) + f" | {stp} | {top} |")
    w("")
    out["absence_error"] = [err_abs, err_n]
    w(f"- **Diagnostika chyby merania:** „preukázaná absencia“ pri skutočnej výhode kandidáta ≥ 1,10 v dátach "
      f"zamietajúceho kroku: {rep.ci_s(err_abs, err_n, d=2)} zamietnutých svetov s takou pravdou (cieľ ≤ 2,5 %; na L sú "
      "dáta vybraného kandidáta nadhodnotené proti jeho populačnej pravde, horná hranica PF je tam vyššia a absencia sa "
      "vyhlasuje zdržanlivo — nízka chyba na L je dôsledok výberu a neprenáša sa na nezávislé dáta).")
    w("- Interval PF pri zamietnutí pre náklady (krok 9) je zo základného nákladu, nie z dvojitého — klasifikácia "
      "tam ukazuje, či výhoda existuje pri bežnom náklade; dôvod „náklady“ je evidovaný zvlášť.")
    w("")

    # ---- § 7 E3-B
    w("## 7. E3-B: trh s dlhšou históriou (6E) proti MNQ — porovnanie dvoch trhov, nie kauzálny vplyv dĺžky histórie")
    w("")
    w("6E: L 5,74 r., B 3,92 r., WF 24/6, vlastný kalendár a t_req trezoru (3,786 proti 3,768). Pri rovnakom N má 6E "
      "nižšiu frekvenciu; preto aj bunky s rovnakou frekvenciou (N 250 / 840 / 2 520 ≈ frekvencia MNQ pri 150 / 500 / "
      "1 500). Mení sa súčasne trh, kalendár, dĺžka L a B, pomer B/L a WF — rozdiel **nie je** izolovaný vplyv dĺžky "
      "histórie (kontrolovaný experiment patrí do E3-C).")
    w("")
    w("| 6E N | porovnanie s MNQ N | PF | sila produkcia 6E / MNQ | rozdiel (95 % Newcombe) | K8 · diag 6E / MNQ | 6E s kandidátom | FP pri PF 1,00 (6E) |")
    w("|---|---|---|---|---|---|---|---|")
    pairs = [(n, n, "rovnaké N") for n in e3.HIST_N] + [(nf, n, "rovnaká frekvencia")
                                                        for nf, n in zip(e3.HIST_N_FREQ, e3.HIST_N)]
    for n6, nm, lab in pairs:
        for pf in e3.HIST_PF:
            a, b = C.get(("B", "6E", n6, pf), []), A(nm, pf)
            if not a or not b:
                continue
            ka, kb = sum(d["prod"] for d in a), sum(d["prod"] for d in b)
            dd, lo, hi = rep.indep(ka, len(a), kb, len(b))
            k8a, k8b = sum(d["k8diag"] for d in a), sum(d["k8diag"] for d in b)
            w(f"| {n6} | {nm} ({lab}) | {f2(pf)} | {pct(ka / len(a))} / {pct(kb / len(b))} | {pct(dd)} ({pct(lo)} až {pct(hi)}) | "
              f"{pct(k8a / len(a))} / {pct(k8b / len(b))} | {pct(sum(d['has'] for d in a) / len(a), 0)} % | "
              f"{rep.ci_s(ka, len(a), d=2) if pf == 1.00 else '—'} |")
    w("")

    tf_section(w, out)
    practical(w, out)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    CELLS.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print(OUT)


def _target_for_actual(out: dict[str, Any], n_actual: float | None) -> int | None:
    """Cieľové N mriežky, ktorého medián skutočného N kandidáta (PF 1,30, MNQ) je najbližšie k `n_actual`."""
    if not n_actual:
        return None
    pts = [(n, (out["cells"].get(f"A|MNQ|{n}|1.30") or {}).get("nL")) for n in e3.N_GRID]
    pts = [(n, a) for n, a in pts if a]
    if not pts:
        return None
    return min(pts, key=lambda p: abs(math.log(p[1]) - math.log(max(n_actual, 1))))[0]


def tf_section(w: Any, out: dict[str, Any]) -> None:
    """Preklad na TF (H3h): empirické vlastnosti z diagnostiky L, modelované TF ako interval susedov."""
    ld = json.loads((HERE / "15_l_diag.json").read_text(encoding="utf-8"))["rows"]
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in ld:
        if r.get("n") and r.get("n") >= 30:
            by[r["tf"]].append(r)
    emp = {tf: {"n_hyp": len(rs), "per_year": med([r.get("per_year") for r in rs]),
                "p10": float(np.percentile([r["per_year"] for r in rs if r.get("per_year")], 10)),
                "dur": med([r.get("dur_med_min") for r in rs]), "overnight": med([r.get("overnight_share") for r in rs]),
                "shared": med([r.get("shared_day_share") for r in rs]), "neff": med([r.get("n_eff_ratio") for r in rs])}
           for tf, rs in by.items() if len(rs) >= 3}
    known = sorted(emp, key=lambda t: TF_MIN[t])

    def neighbours(tf: str) -> tuple[str | None, str | None]:
        lo = [t for t in known if TF_MIN[t] < TF_MIN[tf]]
        hi = [t for t in known if TF_MIN[t] > TF_MIN[tf]]
        return (lo[-1] if lo else None, hi[0] if hi else None)

    def power(n_actual: float | None, pf: str = "1.30") -> str:
        g = _target_for_actual(out, n_actual)
        c = (out["cells"].get(f"A|MNQ|{g}|{pf}") or {}).get("prod") if g else None
        return f"{pct(c[0] / c[1], 0)} %" if c and c[1] else "—"

    w("## 8. Preklad na timeframe (H3h)")
    w("")
    w("**Empirické** = medián (a p10) hypotéz registra na L ([15](15_L_DIAGNOSTIKA.md)); **modelované** (TF bez "
      "hypotéz v registri) = **interval medzi susednými empirickými TF**, nie bod odvodený z dĺžky sviečky. N na L = "
      "obchody za rok × dĺžka L trhu (skutočné obchody stratégie); sila = celý proces · produkcia pri PF 1,30 z cieľového "
      "N, ktorého medián skutočného N kandidáta je najbližší (len orientačne, MNQ kalendár).")
    w("")
    w("| TF | zdroj | hypotéz | obchodov/rok (medián / p10) | držanie (min) | overnight | spoločné dni | n_eff/n | "
      "N na L: MNQ / 6E / ES (medián) | obchodov v 6-m OOS kúsku | sila PF 1,30 pri N MNQ (medián / p10) |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    rows = {}
    for tf in TFS:
        if tf in emp:
            e = emp[tf]
            src = "empirické" + (f" (nízke n: {e['n_hyp']} hyp.)" if e["n_hyp"] < 10 else "")
            py, p10 = e["per_year"], e["p10"]
            cells = [f"{f2(py, 0)} / {f2(p10, 0)}", f2(e["dur"], 0), f"{pct(e['overnight'], 0)} %",
                     f"{pct(e['shared'], 0)} %", f2(e["neff"])]
            nL = {m: py * MARKET_YEARS[m][0] for m in ("MNQ", "6E", "ES")} if py else {}
            pw = f"{power(nL.get('MNQ'))} / {power(p10 * MARKET_YEARS['MNQ'][0] if p10 else None)}"
            fold = f2(py / 2 if py else None, 0)
        else:
            lo, hi = neighbours(tf)
            src = f"**modelované** ({lo}–{hi})"
            e = {"n_hyp": 0}
            rng_ = lambda k: (f"{f2(min(emp[lo][k], emp[hi][k]), 0)}–{f2(max(emp[lo][k], emp[hi][k]), 0)}"  # noqa: E731
                              if lo and hi and emp[lo].get(k) is not None and emp[hi].get(k) is not None else "—")
            py = None
            cells = [rng_("per_year"), rng_("dur"), "—", "—", "—"]
            nL = {}
            if lo and hi:
                a, b = emp[lo]["per_year"], emp[hi]["per_year"]
                nL = {m: (min(a, b) * MARKET_YEARS[m][0], max(a, b) * MARKET_YEARS[m][0]) for m in ("MNQ", "6E", "ES")}
            pw = (f"{power(nL['MNQ'][0])}–{power(nL['MNQ'][1])}" if nL else "—")
            fold = f"{f2(min(emp[lo]['per_year'], emp[hi]['per_year']) / 2, 0)}–{f2(max(emp[lo]['per_year'], emp[hi]['per_year']) / 2, 0)}" if lo and hi else "—"
        ncell = " / ".join((f2(v, 0) if not isinstance(v, tuple) else f"{f2(v[0], 0)}–{f2(v[1], 0)}") for v in nL.values()) if nL else "—"
        rows[tf] = {"src": src, "per_year": py, "nL": nL}
        w(f"| {tf} | {src} | {e['n_hyp']} | " + " | ".join(cells) + f" | {ncell} | {fold} | {pw} |")
    out["tf"] = rows
    w("")
    w("- **Hĺbka histórie trhov** (L / B v rokoch): " + ", ".join(f"{m} {f2(a, 1)} / {f2(b, 1)}"
                                                              for m, (a, b) in MARKET_YEARS.items()) + ".")
    w("- **Patrí do E3-C** (tu sa nemeria): vplyv držania, overnight, časového zhlukovania a spoločných dní na n_eff "
      "a veľkosť t; rozdiely nákladov a sklzu podľa TF (fill v2 má náklad v tickoch, v R rastie pri menšom stope "
      "krátkych TF; E3-A/B počíta s 0,0329 R); kontrolovaná dĺžka histórie pri rovnakom generátore.")
    w("")


def practical(w: Any, out: dict[str, Any]) -> None:
    """Potrebná história pri frekvencii: vývoj (L), WF, nezávislá validácia (trezor), s produkčnými minimami."""
    w("## 9. Praktická použiteľnosť: potrebná história podľa frekvencie")
    w("")
    w("Cieľ: 80 % sily celého procesu (produkcia) pri PF 1,30 a 1,50 (bodový N\\* z § 4, cieľové N). Prevod na roky "
      "ide cez **skutočné** obchody kandidáta pri N\\* (medián § 2): vývoj = obchody na L / frekvencia; validácia = "
      "obchody v trezore / frekvencia. **Produkčné minimá:** ≥ 50 obchodov v každom roku L (krok 4); WF: 18 mesiacov "
      "prvého učenia + aspoň 2 OOS kúsky po 6 mesiacov (≥ 2,5 roka L) a ≥ 10 obchodov v každom kúsku "
      "(P(najmenší zo 4 kúskov < 10) pri Poissonovi, kúsky po 6 mesiacov — posledný kúsok MNQ má 5 mesiacov, odhad je preto mierne optimistický); krok 4 ako P(≥ 50 v každom z 3 rokov L), „nie“ pri P < 80 %; trezor ≥ 150 obchodov a dĺžka ≥ max(2 r., 30 % L + B). "
      "„nie“ = pri dostupnej histórii trhov (bežne L 3,4 r., B 2,9 r.; najdlhšie ES L 10,7 r., B 4,6 r.) "
      "nevyhodnotiteľné.")
    w("")
    for pf in ("1.30", "1.50"):
        v = out.get("nstar", {}).get("prod", {}).get(pf, {}).get("0.8") or {}
        n80 = v.get("point")
        c = out["cells"].get(f"A|MNQ|{n80}|{pf}") if n80 else None
        nL, nB = (c or {}).get("nL"), (c or {}).get("nB")
        w(f"### PF {pf.replace('.', ',')} — N\\* (80 %) cieľové {n80 or 'nedosiahnuté do 3 000'}"
          + (f", skutočné obchody kandidáta L {f2(nL, 0)} / trezor {f2(nB, 0)}" if nL else ""))
        w("")
        w("| frekvencia | /rok | krok 4: P(≥ 50 v každom z 3 rokov L) | vývoj L (roky) | WF: P(min. kúsok < 10) | trezor ≥ 150 obchodov (roky) | "
          "validácia pri N\\* (roky) | vyhodnotiteľné |")
        w("|---|---|---|---|---|---|---|---|")
        for lab, f in FREQ.items():
            p4 = float(stats.poisson.sf(49, f)) ** 3              # Poisson: ≥ 50 obchodov v každom z 3 rokov L
            g4 = p4 >= 0.8
            p_low = 1 - (1 - float(stats.poisson.cdf(9, f * WF_FOLD_M / 12))) ** 4
            y150 = 150 / f
            yl = (nL / f) if nL else None
            yb = (nB / f) if nB else None
            yl_need = max(yl or 0, 2.5)
            yb_need = max(y150, yb or 0, 2.0, 0.3 / 0.7 * yl_need)   # register.vault_length_ok: B ≥ 30 % (L + B)
            if not n80:
                verdict = "**nie** (cieľ v rozsahu nedosiahnutý)"
            elif not g4:
                verdict = "**nie** (krok 4)"
            elif yl_need <= 3.41 and yb_need <= 2.92:
                verdict = "áno (bežný trh)"
            elif yl_need <= 10.67 and yb_need <= 4.57:
                verdict = "len trh s dlhou históriou"
            else:
                verdict = "**nie** (história)"
            w(f"| {lab} | {f} | {pct(p4, 0)} %{'' if g4 else ' **(nie)**'} | {f2(yl, 1)} (min 2,5) | {pct(p_low, 0)} % | {f2(y150, 1)} | "
              f"{f2(yb, 1)} | {verdict} |")
        w("")
    w("*Model je jednoduchý (stabilná výhoda, konštantná frekvencia, MNQ kalendár); slúži na identifikáciu kombinácií, "
      "ktoré pri dostupnej histórii nemožno spoľahlivo vyhodnotiť, nie ako presný plán.*")


if __name__ == "__main__":
    main()
