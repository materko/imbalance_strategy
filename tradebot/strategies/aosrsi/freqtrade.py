"""AOS 002 RSI Momentum Pro 1.1 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosRsiStrategy"]


class AosRsiStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosrsi"
    ENTRY_TAG_PREFIX = "aosrsi:"

    timeframe = "5m"
