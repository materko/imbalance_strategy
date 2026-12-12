"""AOS 052 Fibonacci Pullback Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosfibo/platforms/multicharts/AosFibo_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosFiboSignal"]


class AosFiboSignal(TradebotSignal):
    STRATEGY_KEY = "aosfibo"
