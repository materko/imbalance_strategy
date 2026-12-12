"""AOS 042 NR4 Breakout Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosNr4Strategy"]


class AosNr4Strategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosnr4"
    ENTRY_TAG_PREFIX = "aosnr4:"

    timeframe = "1h"
