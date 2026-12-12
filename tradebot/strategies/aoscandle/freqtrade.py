"""AOS 005 EMA / VWAP Candle Trailing Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosCandleStrategy"]


class AosCandleStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aoscandle"
    ENTRY_TAG_PREFIX = "aoscandle:"

    timeframe = "5m"
