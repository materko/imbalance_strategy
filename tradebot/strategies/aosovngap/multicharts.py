"""AOS 050 Overnight Gap Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosovngap/platforms/multicharts/AosOvnGap_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosOvnGapSignal"]


class AosOvnGapSignal(TradebotSignal):
    STRATEGY_KEY = "aosovngap"
