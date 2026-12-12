"""AOS 023 MACD Divergence Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosmacddiv/platforms/multicharts/AosMacdDiv_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosMacdDivSignal"]


class AosMacdDivSignal(TradebotSignal):
    STRATEGY_KEY = "aosmacddiv"
