"""AOS 028 Stacked Imbalance Proxy Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosstacked/platforms/multicharts/AosStacked_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosStackedSignal"]


class AosStackedSignal(TradebotSignal):
    STRATEGY_KEY = "aosstacked"
