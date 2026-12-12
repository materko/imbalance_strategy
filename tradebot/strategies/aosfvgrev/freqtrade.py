"""AOS 049 FVG Reversion Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosFvgRevStrategy"]


class AosFvgRevStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosfvgrev"
    ENTRY_TAG_PREFIX = "aosfvgrev:"

    timeframe = "1h"
