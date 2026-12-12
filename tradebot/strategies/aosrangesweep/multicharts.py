"""AOS 020 Range Liquidity Sweep Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosrangesweep/platforms/multicharts/AosRangeSweep_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosRangeSweepSignal"]


class AosRangeSweepSignal(TradebotSignal):
    STRATEGY_KEY = "aosrangesweep"
