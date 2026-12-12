"""AOS 058 Rest of Day Momentum Research 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosRestOfDayStrategy"]


class AosRestOfDayStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosrestofday"
    ENTRY_TAG_PREFIX = "aosrestofday:"

    timeframe = "15m"
