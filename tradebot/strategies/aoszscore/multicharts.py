"""AOS 021 ZScore Mean Reversion Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aoszscore/platforms/multicharts/AosZScore_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosZScoreSignal"]


class AosZScoreSignal(TradebotSignal):
    STRATEGY_KEY = "aoszscore"
