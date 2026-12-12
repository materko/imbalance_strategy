"""Metadáta AOS Average Price Trend Pro 1.0 pre webapp (rámec AOS 007–011 v `aosdonchian.frame`)."""

from __future__ import annotations

from ..aosdonchian.frame import FRAME_NOTES, FRAME_REMOVED
from ..aosdonchian.frame import KIND_TITLES, LAYERS

__all__ = ["FEATURES", "INTENTIONAL_DEFAULT_DIFFS", "KIND_TITLES", "LAYERS", "PARAM_NOTES", "REMOVED_INPUTS"]

#: Pine `trailMode` = `mode` (Každá sviečka → Sviečky, Smerová sviečka → Sviečky + `dirOnly`, Vypnutý), `offsetTicks` = `buffer`,
#: `allowLong/allowShort` = `allowL/allowS`, `qty` cez `fixedQty`; grafické prepínače port nemá.
REMOVED_INPUTS: frozenset[str] = FRAME_REMOVED | {"trailMode", "offsetTicks", "allowLong", "allowShort", "showLabels"}
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()
PARAM_NOTES: dict[str, str] = {**FRAME_NOTES, "bodyMin": "V Pine patrí len modelu C (momentum)."}
FEATURES: list[dict[str, object]] = [
    {"switches": ["slopeFilter"], "params": ["slopeLen"]},
    {"switches": ["c"], "params": ["bodyMin", "atrMult"]},
    {"switches": ["useSession"], "params": ["sessStartHHMM", "sessEndHHMM"]},
    {"switches": ["fixedQty"], "params": ["qty"]},
    {"switches": ["useTP"], "params": ["rr"]},
    {"switches": ["be"], "params": ["beR"]},
]
