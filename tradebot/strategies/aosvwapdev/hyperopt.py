"""Čo o ladení AOS 019 VWAP Deviation Mean Reversion Pro 1.0 vieme."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["AosVwapDevHyperopt"]


class AosVwapDevHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Katalóg AOS (12. 12. 2026): defaulty sú z Pine; cieľ sa fixuje pri vstupe, trailing predvolene vypnutý."
    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}
    AI_ADJUSTABLE = {"size": ("qty", "počet kontraktov")}
    FEATURE_PARAMS: ClassVar[dict[str, str]] = {}
    WARN: ClassVar[dict[str, str]] = {}
