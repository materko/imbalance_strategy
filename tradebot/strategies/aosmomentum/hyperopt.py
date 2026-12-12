"""Čo o ladení AOS 006 Momentum Candle Trailing Pro 1.0 vieme."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["AosMomentumHyperopt"]


class AosMomentumHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Katalóg AOS (11. 12. 2026): defaulty sú z Pine; výstup je sviečkový trailing (výnimka z predvolieb testov)."
    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}
    AI_ADJUSTABLE = {"size": ("qty", "počet kontraktov")}
    FEATURE_PARAMS: ClassVar[dict[str, str]] = {}
    WARN: ClassVar[dict[str, str]] = {}
