"""Jedna syntetická cesta smernice (rýchly model T1) s produkčnými funkciami a prahmi.

Kroky a čo volajú:

| krok | produkčná funkcia | brána |
|---|---|---|
| 3 | `world.rows` stredu mriežky na L | len meranie |
| 4 | `native_hyperopt.run_search(select="plateau", windows=L po rokoch, aggregate="min")`, `overfit.candidate_ok` | PF ≥ 1,25, roky L |
| 5 | `plateau.v2_neighbours` + `plateau.v2_gate` (PF na celom L ako jeden beh) | medián ≥ 0,85, min ≥ 0,70 |
| 6 | `native_hyperopt.walk_forward` + `walkforward.wf_gates` (okná `wf_windows`, 300 / kúsky epoch) | 4 kritériá |
| 9 | `robust.evaluate` nad syntetickým meraním (2× náklad, sviečka neskôr, tercily `atr`) | fee2, delay, atr |
| 8a/8b | `vault.evaluate` na B, k a prah BHY z `register.vault_t_req` (len čítanie) | t, PF, roky |

Nič sa nezapisuje do registra ani do histórie behov. BEST aj PLATEAU sa berú z **toho istého** hľadania (rovnaké
dáta, seed a rozpočet); cesta ďalej pokračuje produkčným výberom PLATEAU.
"""

from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path
from typing import Any

from .runner import SyntheticRunner
from .world import CENTER, GRID, SPACE, Scenario, World

__all__ = ["run_one", "market_constants"]

_MARKET: dict[str, dict[str, Any]] = {}


def market_constants(market: str) -> dict[str, Any]:
    """Okná a prah trezoru trhu (len čítanie produkčných súborov, raz za proces)."""
    if market not in _MARKET:
        from ..register import MARKETS, k_eff_of, l_windows, vault_t_req
        from ..walkforward import train_count, wf_windows

        m = MARKETS[market]
        data = None
        if os.environ.get("CALIBRATION_VAULTS"):     # snapshot experimentu (cli._input_snapshot), nie živý register
            data = json.loads(Path(os.environ["CALIBRATION_VAULTS"]).read_text(encoding="utf-8"))
        vt = vault_t_req(market, data=data)
        _MARKET[market] = {
            "L": l_windows(market), "L_range": f"{m.L[0].replace('-', '')}-{_next_day(m.L[1])}",
            "B_range": f"{m.B[0].replace('-', '')}-{_next_day(m.B[1])}", "wf": wf_windows(market),
            "train": train_count(market), "k": k_eff_of(market, data=data), "t_req_base": vt["t_req_base"],
        }
    return _MARKET[market]


def _next_day(iso: str) -> str:
    from datetime import date, timedelta

    return (date.fromisoformat(iso) + timedelta(days=1)).strftime("%Y%m%d")


def _pf(rows: list[dict[str, Any]]) -> float:
    gp = sum(r["profit_abs"] for r in rows if r["profit_abs"] > 0)
    gl = -sum(r["profit_abs"] for r in rows if r["profit_abs"] < 0)
    return gp / gl if gl > 0 else (math.inf if gp > 0 else 0.0)


def _terciles(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ako `robust._atr_terciles`, ale ATR dňa vstupu nesie syntetický obchod (`atr`)."""
    from tradebot.core.money import profit_factor

    vals = [(r["atr"], r["profit_abs"]) for r in rows]
    if len(vals) < 9:
        return []
    srt = sorted(a for a, _ in vals)
    q1, q2 = srt[int(len(srt) / 3)], srt[int(2 * len(srt) / 3)]
    total = sum(p for _, p in vals)
    out = []
    for name, lo, hi in (("nízke", -math.inf, q1), ("stredné", q1, q2), ("vysoké", q2, math.inf)):
        part = [p for a, p in vals if a <= hi] if name == "nízke" else [p for a, p in vals if lo < a <= hi]
        gp = sum(p for p in part if p > 0)
        gl = -sum(p for p in part if p < 0)
        out.append({"tercile": name, "trades": len(part), "pf": profit_factor(gp, gl),
                    "share": (sum(part) / total) if total > 0 else None})
    return out


def run_one(scn: Scenario, seed: int, amp: float, *, epochs4: int = 200, wf_epochs: int | None = None,
            stop_early: bool = True, runner_cls: type = SyntheticRunner) -> dict[str, Any]:
    """Celá cesta pre jeden svet. `stop_early` = ako automat (po neprejdenom kroku ďalej nejde); False = zmerá
    všetky kroky aj po neprejdení (pre podmienené pravdepodobnosti a zhodu krokov). `runner_cls` = rýchly model
    (`SyntheticRunner`) alebo plný emulátor (`emulated.EmulatedRunner`, T2) nad tým istým svetom."""
    from ..hyperopt import build_plan
    from ..native_hyperopt import overrides, run_search, walk_forward
    from ..overfit import candidate_ok
    from ..plateau import v2_gate, v2_neighbours
    from ..robust import evaluate as robust_evaluate, window_days
    from ..vault import evaluate as vault_evaluate
    from ..walkforward import wf_gates

    mc = market_constants(scn.market)
    t0 = time.perf_counter()
    world = World(scn, seed, amp=amp)
    runner = runner_cls(world)
    quiet = lambda *a, **k: None  # noqa: E731
    rec: dict[str, Any] = {"scenario": scn.id, "seed": seed, "amp": amp, "steps": {}, "times": {}}
    st = rec["steps"]

    def years_of(params: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
        roky, rows = {}, []
        for w in mc["L"]:
            r = runner.rows(params, w)
            roky[w] = {"pf": _pf(r), "trades": len(r), "months": window_days(w) / 30.44}
            rows += r
        return roky, rows

    # krok 3
    roky3, rows3 = years_of(CENTER)
    st["k3"] = {"pf": _pf(rows3), "trades": len(rows3), "true_g": world.edge_of(CENTER)}
    rec["times"]["k3"] = time.perf_counter() - t0

    # krok 4
    t = time.perf_counter()
    plan4 = build_plan(dict(SPACE), strategy="aosapt", goal="break_even", min_trades=50)
    s = run_search(runner, plan4, None, mc["L_range"], epochs=epochs4, seed=seed, windows=mc["L"],
                   aggregate_how="min", select="plateau", log=quiet)
    rec["times"]["k4"] = time.perf_counter() - t
    if s.best is None:
        st["k4"] = {"passed": False, "reason": "bez víťaza"}
        return _finish(rec, t0)
    cand = {k: float(v) for k, v in overrides(plan4, s.best.params).items() if k in GRID}
    best_no = (s.plateau or {}).get("best_epoch", s.best.number)
    best_ep = next((e for e in s.epochs if e.number == best_no), s.best)
    best = {k: float(v) for k, v in overrides(plan4, best_ep.params).items() if k in GRID}
    roky4, rows4 = years_of(cand)
    pf4 = _pf(rows4)
    ok4 = bool(candidate_ok(pf4, roky4))
    gmax = 1.0 if scn.kind != "null" else 0.0
    st["k4"] = {"passed": ok4, "pf": pf4, "trades": len(rows4), "years": {w: round(v["pf"], 3) for w, v in roky4.items()},
                "plateau_true_g": world.edge_of(cand), "best_true_g": world.edge_of(best),
                "plateau_in_region": gmax > 0 and world.edge_of(cand) >= 0.9 * gmax,
                "best_in_region": gmax > 0 and world.edge_of(best) >= 0.9 * gmax,
                "same_choice": cand == best, "params": cand}
    if stop_early and not ok4:
        return _finish(rec, t0)

    # krok 5 — PF na celom L ako jeden beh (ako `cli plateau --v2`)
    t = time.perf_counter()
    center_pf = _pf(runner.rows(cand, mc["L_range"]))
    pfs = []
    for n in v2_neighbours(dict(SPACE), cand):
        rows = runner.rows({**cand, **{k: float(v) for k, v in n["params"].items()}}, mc["L_range"])
        pfs.append(_pf(rows) if rows else 0.0)
    g5 = v2_gate(center_pf, pfs)
    st["k5"] = {"passed": bool(g5["passed"]), "median_ratio": g5.get("median_ratio"), "min_ratio": g5.get("min_ratio"),
                "neighbours": g5.get("neighbours")}
    rec["times"]["k5"] = time.perf_counter() - t
    if stop_early and not st["k5"]["passed"]:
        return _finish(rec, t0)

    # krok 6
    t = time.perf_counter()
    plan6 = build_plan(dict(SPACE), strategy="aosapt", goal="break_even")
    nfold = len(mc["wf"]) - mc["train"]
    ep = wf_epochs or max(1, 300 // nfold)
    wf = walk_forward(runner, plan6, None, mc["wf"], epochs=ep, seed=seed, train_windows=mc["train"],
                      keep_trades=True, log=quiet)
    g6 = wf_gates(wf.folds, plan6.knobs)
    st["k6"] = {k: g6.get(k) for k in ("passed", "pf_ok", "wfe_ok", "positive_ok", "stable_ok", "pf_oos", "wfe",
                                       "positive", "folds")}
    st["k6"]["epochs_per_fold"] = ep
    st["k6"]["jumps"] = len(g6.get("param_jumps") or [])
    st["k6"]["fold_true_g"] = [world.edge_of({k: float(v) for k, v in (f.get("params") or {}).items() if k in GRID})
                               for f in wf.folds]
    rec["times"]["k6"] = time.perf_counter() - t
    if stop_early and not g6["passed"]:
        return _finish(rec, t0)

    # krok 9
    t = time.perf_counter()
    fee2 = runner_cls(world, cost_mult=2.0)
    dly = runner_cls(world, delay=True)
    base, wins, all_f2, all_d = [], [], [], []
    for w in mc["L"]:
        b, f2, d = runner.rows(cand, w), fee2.rows(cand, w), dly.rows(cand, w)
        base += b
        all_f2 += f2
        all_d += d
        wins.append({"window": w, "trades": len(b), "pf": _pf(b), "pf_fee2": _pf(f2), "trades_delay": len(d),
                     "pf_delay": _pf(d), "be": None})
    m = {"windows": mc["L"], "fill": "v2", "skip_roll": "auto", "rows": wins, "base": base, "pf_fee2": _pf(all_f2),
         "pf_delay": _pf(all_d), "trades_delay": len(all_d), "terciles": _terciles(base), "t2": None}
    rep = robust_evaluate(m, profile="synthetic", trials=epochs4)
    v = rep.verdict
    st["k9"] = {"passed": bool(v["fee2"] and v["delay"] and v["atr"]), "passed_delay_exception": bool(v["fee2"] and v["atr"]),
                **{k: bool(x) for k, x in v.items()}, "pf_fee2": m["pf_fee2"], "pf_delay": m["pf_delay"]}
    rec["times"]["k9"] = time.perf_counter() - t
    if stop_early and not st["k9"]["passed"]:
        return _finish(rec, t0)

    # krok 8 — trezor B (izolovane: k a prah sa len čítajú, nič sa neotvára ani nezapisuje)
    t = time.perf_counter()
    rows_b = runner.rows(cand, mc["B_range"])
    ve = vault_evaluate(rows_b, k=mc["k"], market=scn.market, timerange=mc["B_range"], regime_ok=True,
                        t_req_base=mc["t_req_base"], mc_paths=0)
    green_raw = (len(rows_b) >= 200 and ve["pf"] >= 1.15 and ve["t"] >= ve["t_req"] and ve["years_positive"] >= 0.6
                 and (ve["worst_year_pf"] is None or ve["worst_year_pf"] >= 0.90))
    st["k8"] = {"status": ve["status"], "passed": ve["status"] in ("🟡", "✅"), "green_raw": bool(green_raw),
                "t": ve["t"], "t_req": ve["t_req"], "pf": ve["pf"], "trades": ve["trades"],
                "years_positive": ve["years_positive"], "reasons": ve["reasons"][:3]}
    rec["times"]["k8"] = time.perf_counter() - t
    rec["trades_L_center"] = len(rows3)
    return _finish(rec, t0)


def _finish(rec: dict[str, Any], t0: float) -> dict[str, Any]:
    st = rec["steps"]
    order = ("k4", "k5", "k6", "k9", "k8")
    rec["reached"] = [k for k in order if k in st]
    rec["passed_all"] = all(st.get(k, {}).get("passed") for k in order)
    rec["seconds"] = time.perf_counter() - t0
    return rec
