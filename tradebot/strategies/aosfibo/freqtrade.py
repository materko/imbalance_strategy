"""AOS 052 Fibonacci Pullback Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosFiboStrategy"]


class AosFiboStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosfibo"
    ENTRY_TAG_PREFIX = "aosfibo:"

    timeframe = "1h"
