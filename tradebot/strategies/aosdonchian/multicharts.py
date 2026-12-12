"""AOS 007 Donchian Momentum Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosdonchian/platforms/multicharts/AosDonchian_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosDonchianSignal"]


class AosDonchianSignal(TradebotSignal):
    STRATEGY_KEY = "aosdonchian"
