"""AOS 019 VWAP Deviation Mean Reversion Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosVwapDevStrategy"]


class AosVwapDevStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosvwapdev"
    ENTRY_TAG_PREFIX = "aosvwapdev:"

    timeframe = "1h"
