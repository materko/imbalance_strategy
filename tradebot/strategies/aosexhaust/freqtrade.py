"""AOS 024 Trend Exhaustion Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosExhaustStrategy"]


class AosExhaustStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosexhaust"
    ENTRY_TAG_PREFIX = "aosexhaust:"

    timeframe = "1h"
