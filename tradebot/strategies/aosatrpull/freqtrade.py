"""AOS 054 ATR Pullback Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosAtrPullStrategy"]


class AosAtrPullStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosatrpull"
    ENTRY_TAG_PREFIX = "aosatrpull:"

    timeframe = "1h"
