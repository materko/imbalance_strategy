"""AOS 044 Inside Bar Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosInsideStrategy"]


class AosInsideStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosinside"
    ENTRY_TAG_PREFIX = "aosinside:"

    timeframe = "1h"
