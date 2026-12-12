"""AOS 012 Supertrend Trend Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aossupertrend/platforms/multicharts/AosSupertrend_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosSupertrendSignal"]


class AosSupertrendSignal(TradebotSignal):
    STRATEGY_KEY = "aossupertrend"
