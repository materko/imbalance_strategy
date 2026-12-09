"""NY VA BREAKOUT vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["NyVaStrategy"]


class NyVaStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "nyva"
    ENTRY_TAG_PREFIX = "nyva:"

    timeframe = "3m"
