"""Metadáta ORB GAP & GO pre webapp."""

from __future__ import annotations

from typing import Any

from ..base import ChartLayer

REMOVED_INPUTS: frozenset[str] = frozenset()
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()

PARAM_NOTES: dict[str, str] = {
    "gapFilter": "Výskum 2019–2026 na MNQ: filter v smere gapu jediný zlepšil ORB na dátach výberu aj na kontrolných.",
    "rr": "Malý cieľ je zámer: zadanie chcelo vysokú úspešnosť; pri RR 0,5 klesne úspešnosť asi o 10 bodov.",
}

FEATURES: list[dict[str, Any]] = [
    {"switches": ["fixedQty"], "params": ["qty"]},
]

LAYERS: tuple[ChartLayer, ...] = (
    ChartLayer("zones", "Opening range", ("orbgap_zone",), "#2196f3"),
    ChartLayer("entries", "Vstupy", ("orbgap_entry",), "#22c55e"),
    ChartLayer("tpsl", "TP / SL", ("tp_box", "sl_box", "entry", "exit"), "#10b981"),
)

KIND_TITLES: dict[str, str] = {
    "orbgap_zone": "Opening range",
    "orbgap_entry": "Vstup",
    "tp_box": "Cieľ",
    "sl_box": "Stop",
    "entry": "Vstup",
    "exit": "Výstup",
}
