"""AOS 040 Pairs Spread Signal Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aospairs/platforms/multicharts/AosPairs_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosPairsSignal"]


class AosPairsSignal(TradebotSignal):
    STRATEGY_KEY = "aospairs"
