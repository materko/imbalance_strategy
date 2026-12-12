"""AOS 013 Triple EMA Trend Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aostriple/platforms/multicharts/AosTriple_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosTripleSignal"]


class AosTripleSignal(TradebotSignal):
    STRATEGY_KEY = "aostriple"
