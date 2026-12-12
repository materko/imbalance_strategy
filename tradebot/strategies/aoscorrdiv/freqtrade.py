"""AOS 041 Correlation Divergence Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosCorrDivStrategy"]


class AosCorrDivStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aoscorrdiv"
    ENTRY_TAG_PREFIX = "aoscorrdiv:"

    timeframe = "1h"
