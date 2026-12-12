"""Metadáta AOS 005/006 (sviečkový trailing) pre webapp."""

from __future__ import annotations

from typing import Any

from ..aosema.meta import KIND_TITLES, LAYERS

__all__ = ["FEATURES", "INTENTIONAL_DEFAULT_DIFFS", "KIND_TITLES", "LAYERS", "PARAM_NOTES", "REMOVED_INPUTS"]

REMOVED_INPUTS: frozenset[str] = frozenset({"showBoxes", "showMarks", "showDash", "sess", "src"})
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()

PARAM_NOTES: dict[str, str] = {
    "trailMode": "Výnimka z predvolieb testov „bez trailingu“ (12. 12. 2026): sviečkový trailing je jadro stratégie.",
}

FEATURES: list[dict[str, Any]] = [
    {"switches": ["useSession"], "params": ["sessStartHHMM", "sessEndHHMM"]},
    {"switches": ["fixedQty"], "params": ["qty"]},
    {"switches": ["useTP"], "params": ["rr"]},
]
