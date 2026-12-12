"""AOS 057 First Half Hour Momentum Research 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosFirstHalfStrategy"]


class AosFirstHalfStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosfirsthalf"
    ENTRY_TAG_PREFIX = "aosfirsthalf:"

    timeframe = "15m"
