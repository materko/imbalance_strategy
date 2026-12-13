"""Experimenty druhého pilotu (body 4, 6, 7, 8, 9 schválenia z 13. 12. 2026). Len meranie, produkčné prahy sa nemenia.

- `plateau_job` (bod 4): brána plató V2 (`v2_neighbours` + `v2_gate`) na kandidátovi kroku 4 **aj** na skutočnom
  optime, pre tvary výhody (široké plató, úzke, izolované maximá, bez výhody) a úrovne prekryvu obchodov susedov.
- `stab_job` (body 6, 7, 8): walk-forward na L trhu s vlastným delením (kúsky po `chunk` mesiacoch, učenie
  `train_months`), brány `wf_gates` po kritériách a dve experimentálne alternatívy stability:
  * **výkonnostná stabilita** — PF víťaza kúsku k na učení kúsku k+1 / PF víťaza kúsku k+1 tam;
  * **prekryv robustných oblastí** — pevná vzorka konfigurácií sa zmeria na učení každého kúsku, horných 20 % podľa
    PF tvorí robustnú oblasť, Jaccard oblastí susedných kúskov.
- `t2_job` (bod 9): tá istá cesta smernice rýchlym modelom a plným emulátorom na tom istom svete a seede; zhoda
  rozhodnutí po krokoch a obchody.
"""

from __future__ import annotations

import math
import time
from datetime import date, timedelta
from typing import Any

import numpy as np

from .runner import SyntheticRunner
from .world import GRID, SPACE, Scenario, World, grid_x

__all__ = ["plateau_job", "stab_job", "t2_job", "chunk_windows"]


def _pf(rows: list[dict[str, Any]]) -> float:
    gp = sum(r["profit_abs"] for r in rows if r["profit_abs"] > 0)
    gl = -sum(r["profit_abs"] for r in rows if r["profit_abs"] < 0)
    return gp / gl if gl > 0 else (math.inf if gp > 0 else 0.0)


def _plateau_gate(runner: Any, cand: dict[str, float], l_range: str) -> dict[str, Any]:
    from ..plateau import v2_gate, v2_neighbours

    center = _pf(runner.rows(cand, l_range))
    pfs = []
    for n in v2_neighbours(dict(SPACE), cand):
        rows = runner.rows({**cand, **{k: float(v) for k, v in n["params"].items()}}, l_range)
        pfs.append(_pf(rows) if rows else 0.0)
    g = v2_gate(center, pfs)
    return {"passed": bool(g["passed"]), "median_ratio": g.get("median_ratio"), "min_ratio": g.get("min_ratio"),
            "center_pf": center}


def plateau_job(scn: Scenario, seed: int, amp: float, epochs4: int = 200) -> dict[str, Any]:
    from ..hyperopt import build_plan
    from ..native_hyperopt import overrides, run_search
    from ..overfit import candidate_ok
    from .pipeline import market_constants

    mc = market_constants(scn.market)
    world = World(scn, seed, amp=amp)
    runner = SyntheticRunner(world)
    t = time.perf_counter()
    plan = build_plan(dict(SPACE), strategy="aosapt", goal="break_even", min_trades=50)
    s = run_search(runner, plan, None, mc["L_range"], epochs=epochs4, seed=seed, windows=mc["L"],
                   aggregate_how="min", select="plateau", log=lambda *a, **k: None)
    out: dict[str, Any] = {"kind": "plateau", "scenario": scn.id, "seed": seed}
    if s.best is not None:
        cand = {k: float(v) for k, v in overrides(plan, s.best.params).items() if k in GRID}
        roky = {}
        for w in mc["L"]:
            r = runner.rows(cand, w)
            roky[w] = {"pf": _pf(r), "trades": len(r), "months": 12.0}
        allr = [x for w in mc["L"] for x in runner.rows(cand, w)]
        out["k4_passed"] = bool(candidate_ok(_pf(allr), roky))
        out["cand"] = _plateau_gate(runner, cand, mc["L_range"])
        out["cand_true_g"] = world.edge_of(cand)
    out["opt"] = _plateau_gate(runner, world.opt_params(), mc["L_range"])
    # skutočné susedstvo: priemerný Jaccard obchodov suseda o 1 krok (kontrola generátora)
    a = set(world.r_gross(world.opt_params())[0])
    js = []
    for k, (_lo, hi, st) in GRID.items():
        p = dict(world.opt_params())
        p[k] = p[k] + st if p[k] + st <= hi + 1e-9 else p[k] - st
        b = set(world.r_gross(p)[0])
        js.append(len(a & b) / max(1, len(a | b)))
    out["jaccard_1step"] = float(np.mean(js))
    out["seconds"] = time.perf_counter() - t
    return out


def _add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, 1) if d.day == 1 else date(d.year + y, m + 1, min(d.day, 28))


def chunk_windows(market: str, chunk: int) -> list[str]:
    """L trhu po `chunk` mesiacoch (ako `walkforward.wf_windows`, zvyšok kratší ako polovica kúsku k poslednému)."""
    from ..register import MARKETS

    m = MARKETS[market]
    od = date.fromisoformat(m.L[0])
    end = date.fromisoformat(m.L[1]) + timedelta(days=1)
    out = []
    while od < end:
        do = min(_add_months(od, chunk), end)
        if (end - do).days < chunk * 15:
            do = end
        out.append((od, do))
        od = do
    return [f"{a:%Y%m%d}-{b:%Y%m%d}" for a, b in out]


def stab_job(scn: Scenario, seed: int, amp: float, *, chunk: int = 6, train_months: int = 18,
             epochs: int | None = None, opt_seed: int | None = None, sample: int = 120) -> dict[str, Any]:
    from ..hyperopt import build_plan
    from ..native_hyperopt import walk_forward
    from ..walkforward import wf_gates

    windows = chunk_windows(scn.market, chunk)
    train = max(1, round(train_months / chunk))
    nfold = len(windows) - train
    ep = epochs or max(1, 300 // nfold)
    world = World(scn, seed, amp=amp)
    runner = SyntheticRunner(world)
    plan = build_plan(dict(SPACE), strategy="aosapt", goal="break_even")
    t = time.perf_counter()
    wf = walk_forward(runner, plan, None, windows, epochs=ep, seed=seed if opt_seed is None else opt_seed,
                      train_windows=train, keep_trades=True, log=lambda *a, **k: None)
    g = wf_gates(wf.folds, plan.knobs)
    par = [{k: float(v) for k, v in (f.get("params") or {}).items() if k in GRID} for f in wf.folds]
    oos_trades = [len(f.get("trades") or []) for f in wf.folds]
    # alternatíva 1: výkonnostná stabilita
    ratios = []
    for i in range(len(wf.folds) - 1):
        if not par[i] or not par[i + 1]:
            continue
        tr = wf.folds[i + 1]["train"]
        own = _pf([r for w in tr for r in runner.rows(par[i + 1], w)])
        prev = _pf([r for w in tr for r in runner.rows(par[i], w)])
        if own and math.isfinite(own) and own > 0:
            ratios.append(prev / own)
    # alternatíva 2: prekryv robustných oblastí (pevná vzorka konfigurácií, horných 20 % podľa PF učenia)
    rng = np.random.default_rng(seed + 424242)
    pts = []
    for _ in range(sample):
        pts.append({k: lo + int(rng.integers(0, round((hi - lo) / st) + 1)) * st for k, (lo, hi, st) in GRID.items()})
    regions = []
    for f in wf.folds:
        pf = np.array([_pf([r for w in f["train"] for r in runner.rows(p, w)]) for p in pts])
        top = set(np.argsort(-pf, kind="stable")[: max(1, sample // 5)].tolist())
        regions.append(top)
    jac = [len(a & b) / len(a | b) for a, b in zip(regions, regions[1:])]
    truth = [world.edge_of(p) if p else None for p in par]
    return {
        "kind": "stab2", "scenario": scn.id, "seed": seed, "opt_seed": opt_seed, "chunk": chunk, "train": train,
        "folds": nfold, "epochs_per_fold": ep, "oos_trades_fold_median": float(np.median(oos_trades)) if oos_trades else 0,
        **{k: g.get(k) for k in ("passed", "pf_ok", "wfe_ok", "positive_ok", "stable_ok", "pf_oos", "wfe", "positive")},
        "jumps": len(g.get("param_jumps") or []),
        "jump_params": sorted({j.split(" ")[0] for j in (g.get("param_jumps") or [])}),
        "dist": [float(np.sqrt(np.mean((grid_x(a) - grid_x(b)) ** 2))) for a, b in zip(par, par[1:]) if a and b],
        "perf_ratio_min": min(ratios) if ratios else None,
        "perf_ratio_med": float(np.median(ratios)) if ratios else None,
        "region_jaccard_med": float(np.median(jac)) if jac else None,
        "region_jaccard_min": min(jac) if jac else None,
        "true_g": truth, "seconds": time.perf_counter() - t,
    }


def t2_job(scn: Scenario, seed: int, amp: float, epochs4: int = 200) -> dict[str, Any]:
    """Rýchly model vs. plný emulátor na tom istom svete: kroky (stop_early=False), obchody optima a náklady."""
    from dataclasses import replace

    from .emulated import EmulatedRunner
    from .pipeline import market_constants, run_one

    mc = market_constants(scn.market)
    t = time.perf_counter()
    world = World(scn, seed, amp=amp)
    emu = EmulatedRunner(world)
    fast = SyntheticRunner(world)
    opt = world.opt_params()
    re, rf = emu.rows(opt, mc["L_range"]), fast.rows(opt, mc["L_range"])
    # náklad emulátora v R: ideálny výsledok udalosti (SL −1 R, TP +rr R) mínus skutočný zisk
    ideal = [(-1.0 if r["exit_reason"] == "stop_loss" else scn.rr) * 1000.0 for r in re]
    cost_r = float(np.mean([(i - r["profit_abs"]) / 1000.0 for i, r in zip(ideal, re)])) if re else None
    out: dict[str, Any] = {"kind": "t2", "scenario": scn.id, "seed": seed,
                           "opt": {"trades_emu": len(re), "trades_fast": len(rf), "pf_emu": _pf(re), "pf_fast": _pf(rf),
                                   "cost_r_emu": cost_r}}
    out["fast"] = run_one(scn, seed, amp, epochs4=epochs4, stop_early=False)
    if cost_r is not None:     # rýchly model s nákladom zmeraným v emulátore (rovnaké A): oddelí náklad od mechaniky
        out["fast_cost"] = run_one(replace(scn, cost_r=round(cost_r, 4)), seed, amp, epochs4=epochs4, stop_early=False)
    out["emu"] = run_one(scn, seed, amp, epochs4=epochs4, stop_early=False, runner_cls=EmulatedRunner)
    out["seconds"] = time.perf_counter() - t
    return out
