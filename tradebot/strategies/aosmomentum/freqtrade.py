"""AOS 006 Momentum Candle Trailing Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosMomentumStrategy"]


class AosMomentumStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosmomentum"
    ENTRY_TAG_PREFIX = "aosmomentum:"

    timeframe = "5m"
