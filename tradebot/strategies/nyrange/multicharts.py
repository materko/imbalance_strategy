"""NY RANGE 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/nyrange/platforms/multicharts/NyRange_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["NyRangeSignal"]


class NyRangeSignal(TradebotSignal):
    STRATEGY_KEY = "nyrange"
