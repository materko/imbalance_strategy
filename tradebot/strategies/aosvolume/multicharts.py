"""AOS 010 Volume Momentum Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosvolume/platforms/multicharts/AosVolume_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosVolumeSignal"]


class AosVolumeSignal(TradebotSignal):
    STRATEGY_KEY = "aosvolume"
