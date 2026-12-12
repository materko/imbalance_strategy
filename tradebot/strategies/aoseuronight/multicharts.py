"""AOS 059 European Overnight Drift Research 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aoseuronight/platforms/multicharts/AosEuroNight_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosEuroNightSignal"]


class AosEuroNightSignal(TradebotSignal):
    STRATEGY_KEY = "aoseuronight"
