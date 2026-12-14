"""Syntetický runner: to isté rozhranie ako `native_hyperopt.NativeRunner` (`run_many`, `spec`, `workers`,
`fill_mode`, `fee`), ale obchody berie zo syntetického sveta. Produkčné `run_search`, `walk_forward`,
`_plateau_select`, `summary_money` a brány tak bežia **bez zmeny** nad známou pravdou."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Sequence

from tradebot.strategies import get_spec

from .world import GRID, REGF_CHOICES, World

__all__ = ["SyntheticRunner", "window_ts", "params_of_config"]

#: config, ktorého polia nesú 5-rozmernú mriežku (`world.GRID`); jeho logika sa nepoužíva
CARRIER = "aosapt"


def window_ts(w: str) -> tuple[float, float]:
    a, b = w.split("-")
    f = lambda s: datetime.strptime(s, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()  # noqa: E731
    return f(a), f(b)


def params_of_config(c: dict[str, Any]) -> dict[str, float]:
    """Parametre sveta z configu nosiča: mriežka + filter režimu `regf` z poľa `kind` (R5; inde sa ignoruje)."""
    out = {k: float(c[k]) for k in GRID if k in c}
    kind = c.get("kind")
    kind = getattr(kind, "value", kind)
    if kind in REGF_CHOICES:
        out["regf"] = float(REGF_CHOICES.index(kind))
    return out


class SyntheticRunner:
    """`run_many([(config_json, okno)])` -> `[{"rows": [...]}]` zo sveta `world`."""

    fill_mode = "v2"
    fee = 0.0
    inst = None

    def __init__(self, world: World, *, workers: int = 8, cost_mult: float = 1.0, delay: bool = False,
                 one_position: bool = False) -> None:
        self.world = world
        self.one_position = one_position
        self.spec = get_spec(CARRIER)
        self.workers = workers
        self.cost_mult = cost_mult
        self.delay = delay
        self.calls = 0

    def params_of(self, config: str) -> dict[str, float]:
        return params_of_config(json.loads(config))

    def rows(self, params: dict[str, Any], window: str) -> list[dict[str, Any]]:
        a, b = window_ts(window)
        return self.world.rows(params, a, b, cost_mult=self.cost_mult, delay=self.delay,
                               one_position=self.one_position)

    def run_many(self, items: Sequence[tuple[str, str]]) -> list[dict[str, Any]]:
        self.calls += len(items)
        return [{"rows": self.rows(self.params_of(c), w)} for c, w in items]
