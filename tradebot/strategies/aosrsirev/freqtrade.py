"""AOS 018 RSI Mean Reversion Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosRsiRevStrategy"]


class AosRsiRevStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosrsirev"
    ENTRY_TAG_PREFIX = "aosrsirev:"

    timeframe = "1h"
