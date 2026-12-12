"""AOS 046 Opening Volatility Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosopenvol/platforms/multicharts/AosOpenVol_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosOpenVolSignal"]


class AosOpenVolSignal(TradebotSignal):
    STRATEGY_KEY = "aosopenvol"
