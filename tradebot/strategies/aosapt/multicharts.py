"""AOS Average Price Trend Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosapt/platforms/multicharts/AosApt_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosAptSignal"]


class AosAptSignal(TradebotSignal):
    STRATEGY_KEY = "aosapt"
