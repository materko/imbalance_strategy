"""Čo o ladení AOS 057 First Half Hour Momentum Research 1.0 vieme."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["AosFirstHalfHyperopt"]


class AosFirstHalfHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Katalóg AOS Research (12. 12. 2026): defaulty sú z Pine (bez stopu, výstup časom)."
    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}
    AI_ADJUSTABLE = {"size": ("qty", "počet kontraktov")}
    FEATURE_PARAMS: ClassVar[dict[str, str]] = {}
    WARN: ClassVar[dict[str, str]] = {}
