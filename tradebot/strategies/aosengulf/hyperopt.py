"""Čo o ladení AOS 026 Engulfing Reversal Pro 1.0 vieme."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["AosEngulfHyperopt"]


class AosEngulfHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Katalóg AOS (12. 12. 2026): defaulty sú z Pine; výstup je trailing za sviečky (výnimka z predvolieb testov)."
    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}
    AI_ADJUSTABLE = {"size": ("qty", "počet kontraktov")}
    FEATURE_PARAMS: ClassVar[dict[str, str]] = {}
    WARN: ClassVar[dict[str, str]] = {}
