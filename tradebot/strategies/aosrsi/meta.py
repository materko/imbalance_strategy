"""Metadáta AOS 002 RSI Momentum Pro 1.1 pre webapp."""

from __future__ import annotations

from typing import Any

from ..aosema.meta import KIND_TITLES, LAYERS

__all__ = ["FEATURES", "INTENTIONAL_DEFAULT_DIFFS", "KIND_TITLES", "LAYERS", "PARAM_NOTES", "REMOVED_INPUTS"]

REMOVED_INPUTS: frozenset[str] = frozenset({"src", "maOn", "maLen", "boxes", "marks", "dash", "sess"})
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()

PARAM_NOTES: dict[str, str] = {
    "exitMode": "Výnimka z predvolieb testov „bez trailingu“ (12. 12. 2026): RSI trailing, posun na vstup a uzamykanie zisku sú predvolené v Pine.",
}

FEATURES: list[dict[str, Any]] = [
    {"switches": ["useSession"], "params": ["sessStartHHMM", "sessEndHHMM"]},
    {"switches": ["fixedQty"], "params": ["qty"]},
    {"switches": ["beOn"], "params": ["beAt", "beTicks"]},
    {"switches": ["lockOn"], "params": ["lockAt", "lockFirst", "lockStep"]},
    {"switches": ["timeOn"], "params": ["timeBars"]},
]
