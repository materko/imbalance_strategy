"""AOS 018 RSI Mean Reversion Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosrsirev/platforms/multicharts/AosRsiRev_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosRsiRevSignal"]


class AosRsiRevSignal(TradebotSignal):
    STRATEGY_KEY = "aosrsirev"
