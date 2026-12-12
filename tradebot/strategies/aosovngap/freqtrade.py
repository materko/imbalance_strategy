"""AOS 050 Overnight Gap Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosOvnGapStrategy"]


class AosOvnGapStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosovngap"
    ENTRY_TAG_PREFIX = "aosovngap:"

    timeframe = "1h"
