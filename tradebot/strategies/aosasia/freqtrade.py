"""AOS 032 Asia Range Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosAsiaStrategy"]


class AosAsiaStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosasia"
    ENTRY_TAG_PREFIX = "aosasia:"

    timeframe = "15m"
