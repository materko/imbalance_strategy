"""AOS 059 European Overnight Drift Research 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosEuroNightStrategy"]


class AosEuroNightStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aoseuronight"
    ENTRY_TAG_PREFIX = "aoseuronight:"

    timeframe = "15m"
