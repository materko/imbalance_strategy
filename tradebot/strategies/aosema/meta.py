"""Metadáta AOS 003 EMA Trend Pro 1.1 pre webapp (AOS 004 ich preberá)."""

from __future__ import annotations

from typing import Any

from ..base import ChartLayer

#: Pine vstupy, ktoré port nemá: posun na vstup, uzamykanie zisku a trailing sú v predlohe predvolene vypnuté
#: (predvoľby testov: bez trailingu); grafické prepínače.
REMOVED_INPUTS: frozenset[str] = frozenset({"be", "beAt", "lock", "lockStep", "trailMode", "trailAt", "trailATR",
                                            "trailPoints", "trailR", "showEMA2", "showVWAP2", "showBoxes",
                                            "showLabels", "showTable", "src", "sess"})
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()

PARAM_NOTES: dict[str, str] = {
    "sessStartHHMM": "Pine `sess` \"0800-2345\" v čase Europe/Bratislava; rozhoduje čas otvorenia baru.",
}

FEATURES: list[dict[str, Any]] = [
    {"switches": ["useSession"], "params": ["sessStartHHMM", "sessEndHHMM"]},
    {"switches": ["fixedQty"], "params": ["qty"]},
    {"switches": ["useTP"], "params": ["rr"]},
]

LAYERS: tuple[ChartLayer, ...] = (
    ChartLayer("aos_line", "Čiary", ("aos_line",), "#f59e0b"),
    ChartLayer("aos_entry", "Vstup", ("aos_entry",), "#22c55e"),
    ChartLayer("tpsl", "TP / SL", ("tp_box", "sl_box", "entry", "exit"), "#10b981"),
)

KIND_TITLES: dict[str, str] = {
    "aos_line": "Čiara",
    "aos_entry": "Vstup",
    "tp_box": "Cieľ",
    "sl_box": "Stop",
    "entry": "Vstup",
    "exit": "Výstup",
}
