"""AOS 048 Gap And Go Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosgapgo/platforms/multicharts/AosGapGo_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosGapGoSignal"]


class AosGapGoSignal(TradebotSignal):
    STRATEGY_KEY = "aosgapgo"
