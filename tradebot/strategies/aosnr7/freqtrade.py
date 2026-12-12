"""AOS 043 NR7 Breakout Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosNr7Strategy"]


class AosNr7Strategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosnr7"
    ENTRY_TAG_PREFIX = "aosnr7:"

    timeframe = "1h"
