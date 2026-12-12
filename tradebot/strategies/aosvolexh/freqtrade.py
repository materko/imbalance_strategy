"""AOS 031 Volume Exhaustion Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosVolExhStrategy"]


class AosVolExhStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosvolexh"
    ENTRY_TAG_PREFIX = "aosvolexh:"

    timeframe = "1h"
