"""AOS 006 Momentum Candle Trailing Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosmomentum/platforms/multicharts/AosMomentum_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosMomentumSignal"]


class AosMomentumSignal(TradebotSignal):
    STRATEGY_KEY = "aosmomentum"
