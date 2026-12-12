"""AOS 047 Opening Gap Fill Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosGapFillStrategy"]


class AosGapFillStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosgapfill"
    ENTRY_TAG_PREFIX = "aosgapfill:"

    timeframe = "5m"
