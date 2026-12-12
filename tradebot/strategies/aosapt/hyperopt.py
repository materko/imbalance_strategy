"""Čo o ladení AOS Average Price Trend Pro 1.0 vieme."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["AosAptHyperopt"]


class AosAptHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Používateľ 12. 12. 2026: defaulty sú z Pine (SMA 20 z OHLC/4, model A cross), výstup trailing za každú sviečku, vstupný TF 4h."
    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}
    AI_ADJUSTABLE = {"size": ("qty", "počet kontraktov")}
    FEATURE_PARAMS: ClassVar[dict[str, str]] = {}
    WARN: ClassVar[dict[str, str]] = {}
