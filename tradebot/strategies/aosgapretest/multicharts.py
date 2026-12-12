"""AOS 051 Gap Retest Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosgapretest/platforms/multicharts/AosGapRetest_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosGapRetestSignal"]


class AosGapRetestSignal(TradebotSignal):
    STRATEGY_KEY = "aosgapretest"
