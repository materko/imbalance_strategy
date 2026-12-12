"""AOS 058 Rest of Day Momentum Research 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosrestofday/platforms/multicharts/AosRestOfDay_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosRestOfDaySignal"]


class AosRestOfDaySignal(TradebotSignal):
    STRATEGY_KEY = "aosrestofday"
