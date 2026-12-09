"""ORB GAP & GO 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["OrbGapStrategy"]


class OrbGapStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "orbgap"
    ENTRY_TAG_PREFIX = "orbgap:"

    timeframe = "15m"
