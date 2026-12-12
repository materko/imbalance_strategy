"""AOS 060 Overnight Reversal Research 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosovnrev/platforms/multicharts/AosOvnRev_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosOvnRevSignal"]


class AosOvnRevSignal(TradebotSignal):
    STRATEGY_KEY = "aosovnrev"
