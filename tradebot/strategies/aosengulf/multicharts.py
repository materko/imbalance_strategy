"""AOS 026 Engulfing Reversal Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosengulf/platforms/multicharts/AosEngulf_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosEngulfSignal"]


class AosEngulfSignal(TradebotSignal):
    STRATEGY_KEY = "aosengulf"
