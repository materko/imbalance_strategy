"""AOS 007 Donchian Momentum Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosDonchianStrategy"]


class AosDonchianStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosdonchian"
    ENTRY_TAG_PREFIX = "aosdonchian:"

    timeframe = "1h"
