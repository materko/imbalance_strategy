"""AOS 017 Bollinger Mean Reversion Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosBbRevStrategy"]


class AosBbRevStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosbbrev"
    ENTRY_TAG_PREFIX = "aosbbrev:"

    timeframe = "1h"
