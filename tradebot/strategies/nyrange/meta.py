"""Metadáta NY RANGE pre webapp."""

from __future__ import annotations

from typing import Any

from ..base import ChartLayer

#: Pine vstupy, ktoré port vedome nemá
REMOVED_INPUTS: frozenset[str] = frozenset({"tz"})
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()

PARAM_NOTES: dict[str, str] = {
    "riskDollar": "Pine obchoduje pevne 1 kontrakt; port ráta počet z rizika. Pine správanie = Pevný počet kontraktov 1.",
    "pivLen": "Pivot je potvrdený až pivLen sviečok po ňom — kanál sa skladá s oneskorením, ako v Pine.",
}

FEATURES: list[dict[str, Any]] = [
    {"switches": ["fixedQty"], "params": ["qty"]},
    {"switches": ["useTP"], "params": ["rr"]},
    {"switches": ["useMA"], "params": ["maType", "maLen", "maBuf", "maAct", "actR"]},
]

LAYERS: tuple[ChartLayer, ...] = (
    ChartLayer("channel", "Kanál", ("nyrange_channel",), "#e5e7eb"),
    ChartLayer("entries", "Vstupy", ("nyrange_entry",), "#22c55e"),
    ChartLayer("tpsl", "TP / SL", ("tp_box", "sl_box", "entry", "exit"), "#10b981"),
)

KIND_TITLES: dict[str, str] = {
    "nyrange_channel": "Kanál",
    "nyrange_entry": "Vstup",
    "tp_box": "Cieľ",
    "sl_box": "Stop",
    "entry": "Vstup",
    "exit": "Výstup",
}
