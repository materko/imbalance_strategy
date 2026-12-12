"""AOS 015 Parabolic SAR Trend Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosSarStrategy"]


class AosSarStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aossar"
    ENTRY_TAG_PREFIX = "aossar:"

    timeframe = "1h"
