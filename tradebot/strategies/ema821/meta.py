"""Metadáta EMA 8 / 21 CROSS 1.0 pre webapp."""

from __future__ import annotations

from typing import Any

from ..base import ChartLayer

REMOVED_INPUTS: frozenset[str] = frozenset()
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()

PARAM_NOTES: dict[str, str] = {
    "slowLen": "Keď EMA stopu leží na zlej strane vstupu (pri longu nad cenou), obchod sa vynechá.",
}

FEATURES: list[dict[str, Any]] = [
    {"switches": ["useSession"], "params": ["sessStartMin", "sessEndMin"]},
    {"switches": ["fixedQty"], "params": ["qty"]},
]

LAYERS: tuple[ChartLayer, ...] = (
    ChartLayer("ema821_line", "EMA 8 / 21", ("ema821_line",), "#f59e0b"),
    ChartLayer("ema821_entry", "Vstup", ("ema821_entry",), "#22c55e"),
    ChartLayer("tpsl", "TP / SL", ("tp_box", "sl_box", "entry", "exit"), "#10b981"),
)

KIND_TITLES: dict[str, str] = {
    "ema821_line": "EMA",
    "ema821_entry": "Vstup",
    "tp_box": "Cieľ",
    "sl_box": "Stop",
    "entry": "Vstup",
    "exit": "Výstup",
}
