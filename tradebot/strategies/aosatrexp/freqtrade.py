"""AOS 045 ATR Expansion Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosAtrExpStrategy"]


class AosAtrExpStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosatrexp"
    ENTRY_TAG_PREFIX = "aosatrexp:"

    timeframe = "1h"
