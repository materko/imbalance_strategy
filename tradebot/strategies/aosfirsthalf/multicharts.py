"""AOS 057 First Half Hour Momentum Research 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosfirsthalf/platforms/multicharts/AosFirstHalf_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosFirstHalfSignal"]


class AosFirstHalfSignal(TradebotSignal):
    STRATEGY_KEY = "aosfirsthalf"
