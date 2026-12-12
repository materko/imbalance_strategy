"""AOS 021 ZScore Mean Reversion Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosZScoreStrategy"]


class AosZScoreStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aoszscore"
    ENTRY_TAG_PREFIX = "aoszscore:"

    timeframe = "1h"
