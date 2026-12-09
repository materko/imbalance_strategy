"""EMA 8 / 21 CROSS 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["Ema821Strategy"]


class Ema821Strategy(TradebotStrategyBase):
    STRATEGY_KEY = "ema821"
    ENTRY_TAG_PREFIX = "ema821:"

    timeframe = "15m"
