"""NY RANGE 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver: `deploy/freqtrade/user_data/strategies/NyRangeStrategy.py`.
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["NyRangeStrategy"]


class NyRangeStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "nyrange"
    ENTRY_TAG_PREFIX = "nyrange:"

    timeframe = "1m"
