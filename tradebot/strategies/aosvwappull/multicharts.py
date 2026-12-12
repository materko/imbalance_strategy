"""AOS 056 VWAP Pullback Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosvwappull/platforms/multicharts/AosVwapPull_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosVwapPullSignal"]


class AosVwapPullSignal(TradebotSignal):
    STRATEGY_KEY = "aosvwappull"
