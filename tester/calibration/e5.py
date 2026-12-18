"""Výskumná fáza E5 (schválenie 17. 12. 2026): detekcia degradácie výhody pred nasadením.

Metodika: `docs/audity/2026-12-14-alternativy-smernice/41_METODIKA_E5.md`. Svety sú svety E2 (`e2.DegradedWorld`):
stabilná výhoda (úroveň 1,50 → κ = 1), dočasné oslabenie so zotavením (medzera v strednej tretine B = tvar `gap` E2,
a v prvej tretine B = podtrieda `EarlyGapWorld`), neskorá strata (`linear_inside`, `sudden_inside`, `linear_trans`) a
skorá strata (`sudden_trans`). Úloha je tá istá ako `e2.run_job` (kroky 4–9, pravda, realizácia, trezor) a navyše
uloží obchody kandidáta na L a v B (zisk v desatinách $, deň uzavretia od začiatku L) — filtre degradácie sa počítajú
až v reporte (`43_e5_report.py`) z uložených obchodov, takže kalibrácia, výber a potvrdenie nemenia svety.

Dve stage: `e5` (sady vývoj a výber) a `e5c` (potvrdenie) — `e5c` sa spustí až po commite zafixovaného výberu
(`44_E5_VYBER.json`). Seedy skalárne: 4 500 000 + sada · 60 000 + bunka · 1 000 + svet.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from typing import Any

import numpy as np

from .e2 import DegradedWorld, kappa, periods

SEED_BASE = 4_500_000
SET_STRIDE = 60_000
CELL_STRIDE = 1_000
SETS = ("vyvoj", "vyber", "potvrdenie")
W = 200
#: (skupina, scenár, tvar, nástup, úroveň T, PF optima, N)
CELLS: tuple[tuple[str, str, str, str, float, float, int], ...] = (
    *[("stabilna", f"stable_pf{pf:.2f}", "sudden", "trans", 1.50, pf, n) for pf in (1.30, 1.50, 1.75) for n in (1000, 3000)],
    ("stabilna", "stable_pf1.50", "sudden", "trans", 1.50, 1.50, 2000),        # referenčný bod K8 · diag (E3)
    ("stabilna", "stable_pf1.75", "sudden", "trans", 1.50, 1.75, 750),         # referenčný bod K8 · diag (E3)
    *[("neskora", reg, shape, onset, t, 1.50, n) for reg, shape, onset in
      (("linear_inside", "linear", "inside"), ("sudden_inside", "sudden", "inside"), ("linear_trans", "linear", "trans"))
      for t in (1.00, 0.90) for n in (1000, 3000)],
    ("neskora", "linear_inside", "linear", "inside", 1.00, 1.50, 2000),        # referenčný bod pri degradácii
    *[("docasna", reg, shape, "trans", 1.50, 1.50, n) for reg, shape in (("gap_mid", "gap"), ("gap_early", "gap_early"))
      for n in (1000, 3000)],
    *[("skora", "sudden_trans", "sudden", "trans", 1.00, 1.50, n) for n in (1000, 3000)],
)


@dataclass
class EarlyGapWorld(DegradedWorld):
    """Dočasné oslabenie na začiatku B: prvá tretina B bez čistej výhody optima (κ(1,00)), inak úroveň T (κ(T))."""

    def __post_init__(self) -> None:
        shape = self.shape
        self.shape = "sudden"              # základ: náhla zmena na úroveň T od prechodu (pri T 1,50 bez zmeny)
        super().__post_init__()
        self.shape = shape
        s = self.scenario
        tb0, tb1 = periods(s.market)["B"]
        third = (tb1 - tb0) / 3
        t = self.t_open
        first = (t >= tb0) & (t < tb0 + third)
        self._m = np.where(first, kappa(min(self.level, 1.00), s.rr, s.cost_r), self._m)


def _world(job: dict[str, Any], amp: float) -> DegradedWorld:
    from .world import Scenario

    cls = EarlyGapWorld if job["shape"] == "gap_early" else DegradedWorld
    return cls(Scenario(**job["scn"]), job["seed"], amp=amp, shape=job["shape"], onset=job["onset"], level=job["level"])


def plan(sets: tuple[str, ...] = ("vyvoj", "vyber")) -> list[dict[str, Any]]:
    from .e2 import base_scenario

    jobs: list[dict[str, Any]] = []
    for si, st in enumerate(SETS):
        if st not in sets:
            continue
        for c, (grp, reg, shape, onset, lvl, pf, n) in enumerate(CELLS):
            scn = asdict(replace(base_scenario(), pf=pf, trades_L=n))
            jobs += [{"kind": "e5", "set": st, "group": grp, "regime": reg, "scn": scn, "shape": shape, "onset": onset,
                      "level": lvl, "pf_target": pf, "n_target": n, "cell": c,
                      "seed": SEED_BASE + si * SET_STRIDE + c * CELL_STRIDE + i} for i in range(W)]
    seeds = [j["seed"] for j in jobs]
    if len(set(seeds)) != len(seeds) or max(seeds) >= 4_700_000:
        raise ValueError("e5: seedy mimo bloku 4 500 000 – 4 699 999 alebo duplicitné")
    for j in jobs:
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    return jobs


def run_job(job: dict[str, Any], amp: float) -> dict[str, Any]:
    """To isté ako `e2.run_job` (kroky, pravda, realizácia, zložky trezoru) + uložené obchody kandidáta na L a v B."""
    from .alternatives import alt_job
    from .e0 import vault_parts
    from .e2 import _pf, _wr, onset_ts
    from .runner import SyntheticRunner
    from .world import Scenario

    scn = Scenario(**job["scn"])
    world = _world(job, amp)
    out = alt_job(scn, job["seed"], amp, unified=True, epochs4=200, schemes=("prod", "K8"), early_exit=False, world=world)
    out.update(cell=job["cell"], regime=job["regime"], level=job["level"], part="e5", set=job["set"],
               group=job["group"], n_target=job["n_target"], pf_target=job["pf_target"], onset=job["onset"])
    cand = (out.get("steps") or {}).get("k4", {}).get("params")
    if not cand:
        return out
    per = periods(scn.market)
    out["truth_e2"] = {k: world.truth(cand, w) for k, w in per.items()}
    out["truth_e2"]["opt_B"] = world.truth(world.opt_params(), per["B"])
    out["truth_e2"]["opt_post"] = world.truth(world.opt_params(), per["post"])
    runner = SyntheticRunner(world, one_position=True)
    out["realized"] = {k: {"pf": _pf(r := runner.rows(cand, _wr(*w))), "n": len(r)} for k, w in per.items()}
    out["vault"] = vault_parts(world, runner, cand, scn.market)
    l0 = per["L"][0]

    def pack(rows: list[dict[str, Any]]) -> dict[str, list[int]]:
        day = [int((datetime.fromisoformat(str(r["close_date"]).replace("Z", "+00:00")).timestamp() - l0) // 86400)
               for r in rows]
        return {"p": [int(round(r["profit_abs"] * 10)) for r in rows], "d": day}

    out["trades"] = {"L": pack(runner.rows(cand, _wr(*per["L"]))), "B": pack(runner.rows(cand, _wr(*per["B"])))}
    out["onset_day"] = int((onset_ts(job["onset"], scn.market) - l0) // 86400)
    out["b_days"] = [int((per["B"][0] - l0) // 86400), int((per["B"][1] - l0) // 86400)]
    return out
