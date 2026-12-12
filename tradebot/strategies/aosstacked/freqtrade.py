"""AOS 028 Stacked Imbalance Proxy Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosStackedStrategy"]


class AosStackedStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosstacked"
    ENTRY_TAG_PREFIX = "aosstacked:"

    timeframe = "1h"
