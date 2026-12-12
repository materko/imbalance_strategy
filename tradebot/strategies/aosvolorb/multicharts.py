"""AOS 061 Volatility ORB Research 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosvolorb/platforms/multicharts/AosVolOrb_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosVolOrbSignal"]


class AosVolOrbSignal(TradebotSignal):
    STRATEGY_KEY = "aosvolorb"
