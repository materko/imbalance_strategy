"""AOS 009 Volatility Squeeze Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosSqueezeStrategy"]


class AosSqueezeStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aossqueeze"
    ENTRY_TAG_PREFIX = "aossqueeze:"

    timeframe = "1h"
