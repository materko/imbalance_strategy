"""AOS 031 Volume Exhaustion Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosvolexh/platforms/multicharts/AosVolExh_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosVolExhSignal"]


class AosVolExhSignal(TradebotSignal):
    STRATEGY_KEY = "aosvolexh"
