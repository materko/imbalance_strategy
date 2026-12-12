"""Čo o ladení AOS 004 VWAP Trend Pro 1.0 vieme."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["AosVwapHyperopt"]


class AosVwapHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Katalóg AOS 004 (11. 12. 2026): defaulty sú z Pine (denný VWAP, pullback B, ATR 1,5, RR 2)."
    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}
    AI_ADJUSTABLE = {"size": ("qty", "počet kontraktov")}
    FEATURE_PARAMS: ClassVar[dict[str, str]] = {}
    WARN: ClassVar[dict[str, str]] = {}
