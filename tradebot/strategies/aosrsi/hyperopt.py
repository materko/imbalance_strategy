"""Čo o ladení AOS 002 RSI Momentum Pro 1.1 vieme."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["AosRsiHyperopt"]


class AosRsiHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Katalóg AOS (11. 12. 2026): defaulty sú z Pine; výstup je RSI trailing a ochrana zisku (výnimka z predvolieb testov)."
    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}
    AI_ADJUSTABLE = {"size": ("qty", "počet kontraktov")}
    FEATURE_PARAMS: ClassVar[dict[str, str]] = {}
    WARN: ClassVar[dict[str, str]] = {}
