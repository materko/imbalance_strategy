"""AOS 044 Inside Bar Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosinside/platforms/multicharts/AosInside_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosInsideSignal"]


class AosInsideSignal(TradebotSignal):
    STRATEGY_KEY = "aosinside"
