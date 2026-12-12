"""AOS 040 Pairs Spread Signal Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosPairsStrategy"]


class AosPairsStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aospairs"
    ENTRY_TAG_PREFIX = "aospairs:"

    timeframe = "1h"
