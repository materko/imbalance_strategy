"""AOS 013 Triple EMA Trend Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosTripleStrategy"]


class AosTripleStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aostriple"
    ENTRY_TAG_PREFIX = "aostriple:"

    timeframe = "1h"
