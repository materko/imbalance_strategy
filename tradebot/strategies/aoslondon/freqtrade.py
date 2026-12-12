"""AOS 033 London Sweep Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosLondonStrategy"]


class AosLondonStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aoslondon"
    ENTRY_TAG_PREFIX = "aoslondon:"

    timeframe = "15m"
