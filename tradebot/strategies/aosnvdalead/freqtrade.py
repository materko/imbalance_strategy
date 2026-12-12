"""AOS 039 NVDA Lead Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosNvdaLeadStrategy"]


class AosNvdaLeadStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosnvdalead"
    ENTRY_TAG_PREFIX = "aosnvdalead:"

    timeframe = "1h"
