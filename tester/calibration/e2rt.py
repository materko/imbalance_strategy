"""Nezávislé doplnenie `regime_trans` (E2-RT, schválenie 16. 12. 2026): bunka `regime_trans` T = 1,00 z E2 na nových
seedoch, ktoré žiadny beh ani dymový test predtým nepoužil.

Metodika: `docs/audity/2026-12-14-alternativy-smernice/22_METODIKA_E2RT.md`. Generátor, úloha (`e2.run_job`),
amplitúda, snapshot registra aj overenie úrovní sú tie isté ako v E2 (`0875c5632`); mení sa len zoznam seedov.
Pôvodná bunka E2 ostáva nedotknutá a vyhodnocuje sa zvlášť.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from .e2 import LEVELS, REGIMES, VERIFY_SEED, base_scenario
from .e2 import plan as e2_plan

SEED_BASE = 3_580_000            # blok 3 580 000 – 3 589 999 nikdy nepoužitý (overené pred registráciou)
SMOKE_SEEDS = (4_900_000, 5_000_000)   # vyhradené len dymovým a technickým testom (od 16. 12. 2026)
N_WORLDS = 700
REGIME = "regime_trans"
LEVEL = 1.00


def plan() -> list[dict[str, Any]]:
    """Pevný plán: `regime_trans` T 1,00, seedy 3 580 000 – 3 580 699; bunka má to isté číslo ako v E2."""
    i = [n for n, _, _ in REGIMES].index(REGIME)
    _, shape, onset = REGIMES[i]
    cell = i * len(LEVELS) + LEVELS.index(LEVEL)
    base = asdict(base_scenario())
    jobs = [{"kind": "e2", "part": "e2rt", "scn": base, "seed": SEED_BASE + w, "cell": cell, "regime": REGIME,
             "shape": shape, "onset": onset, "level": LEVEL} for w in range(N_WORLDS)]
    seeds = {j["seed"] for j in jobs}
    used = {j["seed"] for j in e2_plan()} | set(range(VERIFY_SEED, VERIFY_SEED + 40))
    if seeds & used or any(SMOKE_SEEDS[0] <= x < SMOKE_SEEDS[1] for x in seeds):
        raise ValueError("e2rt: seedy plánu sa prekrývajú s E2, overením úrovní alebo dymovým rozsahom")
    for j in jobs:
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    return jobs
