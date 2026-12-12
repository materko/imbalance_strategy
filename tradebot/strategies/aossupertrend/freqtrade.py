"""AOS 012 Supertrend Trend Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosSupertrendStrategy"]


class AosSupertrendStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aossupertrend"
    ENTRY_TAG_PREFIX = "aossupertrend:"

    timeframe = "1h"
