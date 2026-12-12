"""AOS 053 FVG Pullback Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosfvgpull/platforms/multicharts/AosFvgPull_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosFvgPullSignal"]


class AosFvgPullSignal(TradebotSignal):
    STRATEGY_KEY = "aosfvgpull"
