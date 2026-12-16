"""Výskumná fáza E3-A a E3-B (schválenie 16. 12. 2026): štatistická sila a ochrana celej cesty smernice podľa počtu
obchodov, populačného PF a trhu s rozdielnou históriou.

Metodika: `docs/audity/2026-12-14-alternativy-smernice/37_METODIKA_E3AB.md`. Svet je svet E2 (`e2.DegradedWorld`)
**bez degradácie** (úroveň 1,50 → κ = 1): stabilná výhoda s cieľovým čistým PF optima `pf` na L a v B, `trades_L`
obchodov optima na L, binárna rodina (iné rodiny `DegradedWorld` nepodporuje — E3-C). Úloha je `e2.run_job` (kroky 4,
5, WF prod a K8, 9, 8, pravda a realizácia) bez zmeny, doplnená o počty (IS = prvý učiaci blok WF, WF OOS, trezor, dni,
mesiace, obchody za rok), n_eff, intervaly PF z dát a príznaky minimálnej vzorky pre klasifikáciu výsledku. Seedy sú
skalárne ako v E2 (4 300 000 + bunka · 1 000 + svet).
"""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from datetime import date, datetime, timezone
from typing import Any

import numpy as np

SEED_BASE = 4_300_000            # nepoužitý blok (3,0–4,2 M obsadili confirm_alt, E0, E1, E2; 4,9 M+ dymové)
CELL_STRIDE = 1_000
N_GRID = (50, 100, 150, 200, 300, 500, 750, 1000, 1500, 2000, 3000)
PF_GRID = (1.00, 1.10, 1.20, 1.22, 1.30, 1.40, 1.42, 1.50, 1.75, 2.00)
W_NULL, W_POWER = 400, 100
W_VALID = 800                      # bunka N 1 000, PF 1,50 MNQ = svet r150 (zhoda s E2, ekvivalencia ± 10 b. b.)
HIST_N = (150, 500, 1500)          # E3-B: 6E pri rovnakom N ako MNQ
HIST_N_FREQ = (250, 840, 2520)     # E3-B: 6E pri rovnakej frekvencii ako MNQ N 150 / 500 / 1 500 (× 5,74 / 3,41)
HIST_PF = (1.00, 1.30, 1.50)
HIST_MARKETS = ("6E",)
BOOT = 2_000
WF_FOLD_MIN = 10                   # minimum obchodov v každom OOS kúsku WF (minimálna vzorka, klasifikácia)


def _scn(pf: float, n: int, market: str = "MNQ") -> dict[str, Any]:
    from .e2 import base_scenario

    return asdict(replace(base_scenario(), pf=pf, trades_L=n, market=market))


def plan() -> list[dict[str, Any]]:
    """Pevný plán: E3-A jadro (MNQ) a E3-B (6E pri rovnakom N aj pri rovnakej frekvencii)."""
    cells: list[tuple[str, str, int, float]] = []
    for n in N_GRID:
        for pf in PF_GRID:
            cells.append(("A", "MNQ", n, pf))
    for mk in HIST_MARKETS:
        for n in HIST_N + HIST_N_FREQ:
            for pf in HIST_PF:
                cells.append(("B", mk, n, pf))
    jobs: list[dict[str, Any]] = []
    for c, (part, mk, n, pf) in enumerate(cells):
        w = W_VALID if (part, n, pf) == ("A", 1000, 1.50) else (W_NULL if pf == 1.00 else W_POWER)
        jobs += [{"kind": "e3", "part": part, "scn": _scn(pf, n, mk), "seed": SEED_BASE + c * CELL_STRIDE + i,
                  "cell": c, "market": mk, "n_target": n, "pf_target": pf} for i in range(w)]
    seeds = [j["seed"] for j in jobs]
    if len(set(seeds)) != len(seeds) or max(seeds) >= 4_500_000:
        raise ValueError("e3: seedy mimo vyhradeného bloku 4 300 000 – 4 499 999 alebo duplicitné")
    for j in jobs:
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    return jobs


def pf_ci(rows: list[dict[str, Any]], rng: np.random.Generator, B: int = BOOT) -> tuple[float | None, float | None]:
    """95 % percentilový interval PF z blokového bootstrapu po kalendárnych mesiacoch (závislosť vnútri mesiaca)."""
    if len(rows) < 5:
        return None, None
    x = np.array([r["profit_abs"] for r in rows], dtype=float)
    mon = np.array([str(r["close_date"])[:7] for r in rows])
    _u, inv = np.unique(mon, return_inverse=True)
    M = int(inv.max()) + 1
    pos = np.bincount(inv, weights=np.maximum(x, 0), minlength=M)
    neg = np.bincount(inv, weights=np.maximum(-x, 0), minlength=M)
    idx = rng.integers(0, M, (B, M))
    gp, gl = pos[idx].sum(axis=1), neg[idx].sum(axis=1)
    pf = np.where(gl > 0, gp / np.where(gl > 0, gl, 1.0), np.inf)
    return float(np.quantile(pf, 0.025)), float(np.quantile(pf, 0.975))


def _counts(rows: list[dict[str, Any]], years: float) -> dict[str, Any]:
    days = {str(r["open_date"])[:10] for r in rows}
    months = {str(r["open_date"])[:7] for r in rows}
    return {"n": len(rows), "days": len(days), "months": len(months), "per_year": len(rows) / years if years else None}


def run_job(job: dict[str, Any], amp: float) -> dict[str, Any]:
    from ..register import MARKETS
    from ..robust import window_days
    from ..smernica.rules import years_ok, years_positive_ok
    from .alternatives import _pf, n_eff
    from .e2 import _add_months, periods, run_job as e2_run, world_of
    from .pipeline import market_constants
    from .runner import SyntheticRunner

    e2_job = {**job, "shape": "sudden", "onset": "trans", "level": 1.50, "regime": f"e3-{job['part']}"}
    out = e2_run(e2_job, amp)
    out.update(part=job["part"], market=job["market"], n_target=job["n_target"], pf_target=job["pf_target"])
    st = out.get("steps") or {}
    cand = (st.get("k4") or {}).get("params")
    ex: dict[str, Any] = {"search_winner": bool(cand)}
    if cand:
        world = world_of(e2_job, amp)                      # ten istý deterministický svet ako v e2.run_job
        runner = SyntheticRunner(world, one_position=True)
        per = periods(job["market"])
        mc = market_constants(job["market"])
        m = MARKETS[job["market"]]

        def wr(a: float, b: float) -> str:
            f = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y%m%d")  # noqa: E731
            return f"{f(a)}-{f(b)}"

        yrs = {k: (per[k][1] - per[k][0]) / (365.25 * 86400) for k in ("L", "B")}
        rows_L = runner.rows(cand, wr(*per["L"]))
        rows_B = runner.rows(cand, wr(*per["B"]))
        l0 = date.fromisoformat(m.L[0])
        first = f"{l0.strftime('%Y%m%d')}-{_add_months(l0, m.wf[0]).strftime('%Y%m%d')}"   # prvý učiaci blok WF
        roky = {}
        for w in mc["L"]:
            r = runner.rows(cand, w)
            roky[w] = {"pf": _pf(r), "trades": len(r), "months": window_days(w) / 30.44}
        k4 = st.get("k4") or {}
        k6 = st.get("k6") or {}
        rng = np.random.default_rng([job["seed"], 7])
        ciL, ciB = pf_ci(rows_L, rng), pf_ci(rows_B, rng)
        ex.update(L=_counts(rows_L, yrs["L"]), B=_counts(rows_B, yrs["B"]),
                  is_first_train=len(runner.rows(cand, first)),
                  wf_oos=(k6.get("prod") or {}).get("oos_trades"),
                  wf_oos_min=(k6.get("prod") or {}).get("oos_trades_min"),
                  wf_oos_min_k8=(k6.get("K8") or {}).get("oos_trades_min"),
                  neff_L=n_eff([r["profit_abs"] for r in rows_L])["n_eff"],
                  neff_B=n_eff([r["profit_abs"] for r in rows_B])["n_eff"],
                  pf_ci_L=list(ciL), pf_ci_B=list(ciB),
                  years_ok_L=bool(years_ok({w: {"trades": y["trades"], "months": y["months"]} for w, y in roky.items()})),
                  k4_pf_ok=(k4.get("pf") or 0) >= 1.25,
                  k4_years_positive=bool(years_positive_ok(roky)))
    out["e3"] = ex
    return out
