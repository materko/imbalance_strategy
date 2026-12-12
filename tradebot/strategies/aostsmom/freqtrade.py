"""AOS 062 Time Series Momentum Research 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosTsMomStrategy"]


class AosTsMomStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aostsmom"
    ENTRY_TAG_PREFIX = "aostsmom:"

    timeframe = "1d"
