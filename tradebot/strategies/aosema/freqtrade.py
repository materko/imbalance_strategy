"""AOS 003 EMA Trend Pro 1.1 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosEmaStrategy"]


class AosEmaStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosema"
    ENTRY_TAG_PREFIX = "aosema:"

    timeframe = "5m"
