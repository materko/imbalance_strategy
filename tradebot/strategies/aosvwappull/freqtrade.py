"""AOS 056 VWAP Pullback Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosVwapPullStrategy"]


class AosVwapPullStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosvwappull"
    ENTRY_TAG_PREFIX = "aosvwappull:"

    timeframe = "15m"
