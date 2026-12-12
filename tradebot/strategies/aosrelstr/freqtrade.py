"""AOS 037 NQ ES Relative Strength Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosRelStrStrategy"]


class AosRelStrStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosrelstr"
    ENTRY_TAG_PREFIX = "aosrelstr:"

    timeframe = "1h"
