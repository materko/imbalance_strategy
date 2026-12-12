"""AOS 017 Bollinger Mean Reversion Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosbbrev/platforms/multicharts/AosBbRev_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosBbRevSignal"]


class AosBbRevSignal(TradebotSignal):
    STRATEGY_KEY = "aosbbrev"
