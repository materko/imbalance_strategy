"""AOS 011 ROC Momentum Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosRocStrategy"]


class AosRocStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosroc"
    ENTRY_TAG_PREFIX = "aosroc:"

    timeframe = "1h"
