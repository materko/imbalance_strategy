"""AOS 034 NY Reversal Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosnyrev/platforms/multicharts/AosNyRev_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosNyRevSignal"]


class AosNyRevSignal(TradebotSignal):
    STRATEGY_KEY = "aosnyrev"
