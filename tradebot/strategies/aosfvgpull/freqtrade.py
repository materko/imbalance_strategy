"""AOS 053 FVG Pullback Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosFvgPullStrategy"]


class AosFvgPullStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosfvgpull"
    ENTRY_TAG_PREFIX = "aosfvgpull:"

    timeframe = "1h"
