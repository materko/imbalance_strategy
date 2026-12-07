"""Čo o ladení EMA 8 / 21 CROSS 1.0 vieme — odporúčania, varovania, väzby."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["Ema821Hyperopt"]


class Ema821Hyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Zadanie používateľa: EMA 8 vstup, EMA 21 stop, cieľ 2 R — defaulty sú zo zadania."

    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}

    AI_ADJUSTABLE = {
        "size": ("qty", "počet kontraktov"),
    }

    FEATURE_PARAMS: ClassVar[dict[str, str]] = {}

    WARN: ClassVar[dict[str, str]] = {
        "fastLen": "Dĺžky EMA ladiť opatrne — meranie odrazov (25. 11. 2026) dalo EMA 8 len ~3 p. b. nad náhodou.",
    }
