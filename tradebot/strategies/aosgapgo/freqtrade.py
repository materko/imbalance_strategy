"""AOS 048 Gap And Go Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosGapGoStrategy"]


class AosGapGoStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosgapgo"
    ENTRY_TAG_PREFIX = "aosgapgo:"

    timeframe = "5m"
