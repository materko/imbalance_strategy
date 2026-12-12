"""AOS 055 Structure Retest Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosRetestStrategy"]


class AosRetestStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosretest"
    ENTRY_TAG_PREFIX = "aosretest:"

    timeframe = "1h"
