"""AOS 041 Correlation Divergence Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aoscorrdiv/platforms/multicharts/AosCorrDiv_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosCorrDivSignal"]


class AosCorrDivSignal(TradebotSignal):
    STRATEGY_KEY = "aoscorrdiv"
