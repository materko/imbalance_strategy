"""AOS 055 Structure Retest Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosretest/platforms/multicharts/AosRetest_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosRetestSignal"]


class AosRetestSignal(TradebotSignal):
    STRATEGY_KEY = "aosretest"
