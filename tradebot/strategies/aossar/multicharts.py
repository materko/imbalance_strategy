"""AOS 015 Parabolic SAR Trend Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aossar/platforms/multicharts/AosSar_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosSarSignal"]


class AosSarSignal(TradebotSignal):
    STRATEGY_KEY = "aossar"
