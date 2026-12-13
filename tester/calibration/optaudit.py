"""Audit optimalizátora (časť 1) a ukazovateľa stability parametrov (časť 2) na syntetických svetoch.

- `search_job`: jedno hľadanie `run_search` na trénovacom okne prvého kúsku WF (18 alebo 24 mesiacov L) pri danom
  rozpočte a seede. BEST aj PLATEAU z toho istého hľadania (rovnaké dáta, seed a rozpočet). Meria skutočný tvar g
  víťaza, „v optimálnej oblasti“ (g ≥ 0,9), konvergenciu (g priebežného víťaza po 17, 37, 75 … epochách) a čas.
- `wf_job`: walk-forward na danom trhu s rozpočtom `300 / kúsky` (produkcia) alebo pevným na kúsok. Okrem bránu
  `wf_gates` zmeria alternatívne ukazovatele stability:
  * `perf_ratio`: PF víťaza kúsku k na trénovacích dátach kúsku k+1 / PF víťaza kúsku k+1 tam (1 = rovnako dobrý);
  * `true_g`: skutočný tvar víťazov kúskov (pri stabilnej výhode by mali byť všetky blízko 1);
  * `seed_jumps` / `budget_jumps`: skoky po zopakovaní toho istého WF s iným seedom a s 1 000 epochami na kúsok.
"""

from __future__ import annotations

import itertools
import math
import time
from typing import Any

import numpy as np

from .runner import SyntheticRunner
from .world import GRID, SPACE, Scenario, World, grid_x

__all__ = ["search_job", "wf_job", "CHECKPOINTS"]

CHECKPOINTS = (17, 37, 75, 150, 300, 500, 1000)


def _params(plan: Any, hp: dict[str, Any]) -> dict[str, float]:
    from ..native_hyperopt import overrides

    return {k: float(v) for k, v in overrides(plan, hp).items() if k in GRID}


def search_job(scn: Scenario, world_seed: int, amp: float, budget: int, opt_seed: int) -> dict[str, Any]:
    from ..hyperopt import build_plan
    from ..native_hyperopt import run_search
    from .pipeline import market_constants

    mc = market_constants(scn.market)
    train = mc["wf"][: mc["train"]]
    world = World(scn, world_seed, amp=amp)
    runner = SyntheticRunner(world)
    plan = build_plan(dict(SPACE), strategy="aosapt", goal="break_even")
    t = time.perf_counter()
    s = run_search(runner, plan, None, f"{train[0].split('-')[0]}-{train[-1].split('-')[1]}", epochs=budget,
                   seed=opt_seed, windows=train, aggregate_how="min", select="plateau", log=lambda *a, **k: None)
    sec = time.perf_counter() - t
    out: dict[str, Any] = {"kind": "search", "scenario": scn.id, "world_seed": world_seed, "budget": budget,
                           "opt_seed": opt_seed, "seconds": sec, "evals": runner.calls}
    if s.best is None:
        return {**out, "found": False}
    best_no = (s.plateau or {}).get("best_epoch", s.best.number)
    best_ep = next(e for e in s.epochs if e.number == best_no)
    pb, pp = _params(plan, best_ep.params), _params(plan, s.best.params)
    conv = {}
    run_best = None
    eps = sorted(s.epochs, key=lambda e: e.number)
    for i, e in enumerate(eps, 1):
        if e.usable and (run_best is None or e.loss < run_best.loss):
            run_best = e
        if i in CHECKPOINTS and run_best is not None:
            conv[i] = world.edge_of(_params(plan, run_best.params))
    return {**out, "found": True, "best_g": world.edge_of(pb), "plateau_g": world.edge_of(pp),
            "best_x": grid_x(pb).round(4).tolist(), "plateau_x": grid_x(pp).round(4).tolist(),
            "best_loss": best_ep.loss, "convergence": conv}


def _wf(runner: SyntheticRunner, plan: Any, mc: dict[str, Any], epochs: int, seed: int) -> Any:
    from ..native_hyperopt import walk_forward

    return walk_forward(runner, plan, None, mc["wf"], epochs=epochs, seed=seed, train_windows=mc["train"],
                        keep_trades=True, log=lambda *a, **k: None)


def _pf(rows: list[dict[str, Any]]) -> float:
    gp = sum(r["profit_abs"] for r in rows if r["profit_abs"] > 0)
    gl = -sum(r["profit_abs"] for r in rows if r["profit_abs"] < 0)
    return gp / gl if gl > 0 else (math.inf if gp > 0 else 0.0)


def wf_job(scn: Scenario, seed: int, amp: float, *, epochs: int | None = None, extras: bool = False) -> dict[str, Any]:
    from ..hyperopt import build_plan
    from ..walkforward import wf_gates
    from .pipeline import market_constants

    mc = market_constants(scn.market)
    nfold = len(mc["wf"]) - mc["train"]
    ep = epochs or max(1, 300 // nfold)
    world = World(scn, seed, amp=amp)
    runner = SyntheticRunner(world)
    plan = build_plan(dict(SPACE), strategy="aosapt", goal="break_even")
    t = time.perf_counter()
    wf = _wf(runner, plan, mc, ep, seed)
    sec = time.perf_counter() - t
    g = wf_gates(wf.folds, plan.knobs)
    par = [{k: float(v) for k, v in (f.get("params") or {}).items() if k in GRID} for f in wf.folds]
    ratios = []
    for i in range(len(wf.folds) - 1):
        nxt = wf.folds[i + 1]
        if not par[i] or not par[i + 1]:
            continue
        tr = nxt["train"]
        own = _pf([r for w in tr for r in runner.rows(par[i + 1], w)])
        prev = _pf([r for w in tr for r in runner.rows(par[i], w)])
        if own and math.isfinite(own) and own > 0:
            ratios.append(prev / own)
    out = {"kind": "wf", "scenario": scn.id, "seed": seed, "epochs_per_fold": ep, "folds": nfold, "seconds": sec,
           **{k: g.get(k) for k in ("passed", "pf_ok", "wfe_ok", "positive_ok", "stable_ok", "pf_oos", "wfe")},
           "jumps": len(g.get("param_jumps") or []), "perf_ratio_min": min(ratios) if ratios else None,
           "perf_ratio_med": float(np.median(ratios)) if ratios else None,
           "true_g": [world.edge_of(p) if p else None for p in par],
           "dist": [float(np.sqrt(np.mean((grid_x(a) - grid_x(b)) ** 2))) for a, b in zip(par, par[1:]) if a and b]}
    if extras:
        g_seed = wf_gates(_wf(runner, plan, mc, ep, seed + 777).folds, plan.knobs)
        g_big = wf_gates(_wf(runner, plan, mc, 1000, seed).folds, plan.knobs)
        out["seed_jumps"] = len(g_seed.get("param_jumps") or [])
        out["seed_stable_ok"] = g_seed.get("stable_ok")
        out["budget1000_jumps"] = len(g_big.get("param_jumps") or [])
        out["budget1000_stable_ok"] = g_big.get("stable_ok")
    return out


def seed_dispersion(rows: list[dict[str, Any]]) -> dict[tuple, float]:
    """Priemerná RMS vzdialenosť víťazov (PLATEAU) medzi seedmi optimalizátora pre (scenár, svet, rozpočet)."""
    groups: dict[tuple, list[list[float]]] = {}
    for r in rows:
        if r.get("kind") == "search" and r.get("found"):
            groups.setdefault((r["scenario"], r["world_seed"], r["budget"]), []).append(r["plateau_x"])
    out = {}
    for k, xs in groups.items():
        d = [float(np.sqrt(np.mean((np.array(a) - np.array(b)) ** 2))) for a, b in itertools.combinations(xs, 2)]
        out[k] = float(np.mean(d)) if d else float("nan")
    return out
