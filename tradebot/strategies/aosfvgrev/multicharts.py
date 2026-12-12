"""AOS 049 FVG Reversion Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosfvgrev/platforms/multicharts/AosFvgRev_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosFvgRevSignal"]


class AosFvgRevSignal(TradebotSignal):
    STRATEGY_KEY = "aosfvgrev"
