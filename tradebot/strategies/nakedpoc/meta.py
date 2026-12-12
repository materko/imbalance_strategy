"""Metadáta Naked POC & MSS pre webapp."""

from __future__ import annotations

from typing import Any

from ..base import ChartLayer

REMOVED_INPUTS: frozenset[str] = frozenset({
    "pocColor", "showPOC", "showYoung", "showTested", "entryTF", "be", "beR", "showA", "showB", "showZig",
    "showBOS", "showMSS", "showTouch", "showTrades", "showPanel", "showDisp", "bull", "bear", "opacity"})
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()
PARAM_NOTES: dict[str, str] = {}
FEATURES: list[dict[str, Any]] = []

LAYERS: tuple[ChartLayer, ...] = (
    ChartLayer("poc", "Naked POC", ("np_poc",), "#E000E9"),
    ChartLayer("mss", "MSS", ("np_mss",), "#20BFA9"),
    ChartLayer("entries", "Vstupy", ("np_entry",), "#20BFA9"),
    ChartLayer("tpsl", "TP / SL boxy", ("tp_box", "sl_box", "entry", "exit"), "#20BFA9"),
)

KIND_TITLES: dict[str, str] = {
    "np_poc": "Naked POC (otestovaná)", "np_mss": "MSS", "np_entry": "Vstup",
    "tp_box": "TP box", "sl_box": "SL box", "entry": "Vstup", "exit": "Výstup",
}
