"""AOS 019 VWAP Deviation Mean Reversion Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosvwapdev/platforms/multicharts/AosVwapDev_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosVwapDevSignal"]


class AosVwapDevSignal(TradebotSignal):
    STRATEGY_KEY = "aosvwapdev"
