"""AOS 061 Volatility ORB Research 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosVolOrbStrategy"]


class AosVolOrbStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosvolorb"
    ENTRY_TAG_PREFIX = "aosvolorb:"

    timeframe = "15m"
