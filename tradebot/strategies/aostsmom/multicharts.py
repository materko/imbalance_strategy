"""AOS 062 Time Series Momentum Research 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aostsmom/platforms/multicharts/AosTsMom_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosTsMomSignal"]


class AosTsMomSignal(TradebotSignal):
    STRATEGY_KEY = "aostsmom"
