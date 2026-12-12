"""AOS 004 VWAP Trend Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosvwap/platforms/multicharts/AosVwap_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosVwapSignal"]


class AosVwapSignal(TradebotSignal):
    STRATEGY_KEY = "aosvwap"
