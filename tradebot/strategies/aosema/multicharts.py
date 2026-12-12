"""AOS 003 EMA Trend Pro 1.1 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosema/platforms/multicharts/AosEma_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosEmaSignal"]


class AosEmaSignal(TradebotSignal):
    STRATEGY_KEY = "aosema"
