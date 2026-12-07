"""Čo o ladení NY RANGE 1.0 vieme — odporúčania, varovania, väzby."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["NyRangeHyperopt"]


class NyRangeHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = ("Nová stratégia z Pine (16. 11. 2026) bez výskumu; defaulty sú z Pine. Ladiť pivLen, "
                           "volMode, slLook a rr a overiť na piatich oknách.")

    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}

    AI_ADJUSTABLE = {
        "size": ("qty", "počet kontraktov"),
    }

    FEATURE_PARAMS: ClassVar[dict[str, str]] = {
        "sl": "slLook",
        "tp": "rr",
        "trail": "maLen",
    }

    WARN: ClassVar[dict[str, str]] = {
        "pivLen": "Veľká dĺžka pivotu = kanál sa potvrdí neskoro a v okne 9:30–12:00 ich bude málo.",
        "slLook": "Lookback 1 na 1m grafe dáva veľmi tesný stop — veľa kontraktov a náklady.",
    }
