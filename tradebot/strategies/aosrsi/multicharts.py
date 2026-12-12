"""AOS 002 RSI Momentum Pro 1.1 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosrsi/platforms/multicharts/AosRsi_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosRsiSignal"]


class AosRsiSignal(TradebotSignal):
    STRATEGY_KEY = "aosrsi"
