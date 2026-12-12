"""Čo o ladení AOS 059 European Overnight Drift Research 1.0 vieme."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["AosEuroNightHyperopt"]


class AosEuroNightHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Katalóg AOS Research (12. 12. 2026): defaulty sú z Pine (bez stopu, výstup časom)."
    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}
    AI_ADJUSTABLE = {"size": ("qty", "počet kontraktov")}
    FEATURE_PARAMS: ClassVar[dict[str, str]] = {}
    WARN: ClassVar[dict[str, str]] = {}
