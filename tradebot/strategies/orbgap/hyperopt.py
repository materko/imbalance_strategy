"""Čo o ladení ORB GAP & GO 1.0 vieme — odporúčania, varovania, väzby."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["OrbGapHyperopt"]


class OrbGapHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = ("Defaulty sú plató z výskumu 2019–2026 (docs/VYSKUM.md); jednotlivý bod nehľadaj, "
                           "zmena má držať aj na susedných hodnotách a v každom roku.")

    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}

    AI_ADJUSTABLE = {
        "size": ("qty", "počet kontraktov"),
    }

    FEATURE_PARAMS: ClassVar[dict[str, str]] = {
        "gap": "gapMinAtr",
        "sl": "stopMode",
        "tp": "rr",
    }

    WARN: ClassVar[dict[str, str]] = {
        "orMinutes": "Pod 30 min (20–25) výskum ukázal slabšie roky 2025–2026.",
        "rr": "RR nad 0,5 zníži úspešnosť pod 70 %; zisk na obchod rastie len mierne.",
    }
