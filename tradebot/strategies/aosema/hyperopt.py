"""Čo o ladení AOS 003 EMA Trend Pro 1.1 vieme."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["AosEmaHyperopt"]


class AosEmaHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Katalóg AOS 003 (11. 12. 2026): defaulty sú z Pine (EMA 50, pullback B, ATR 1,5, RR 2)."
    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}
    AI_ADJUSTABLE = {"size": ("qty", "počet kontraktov")}
    FEATURE_PARAMS: ClassVar[dict[str, str]] = {}
    WARN: ClassVar[dict[str, str]] = {}
