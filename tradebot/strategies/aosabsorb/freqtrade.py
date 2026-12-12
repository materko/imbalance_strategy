"""AOS 029 Absorption Proxy Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosAbsorbStrategy"]


class AosAbsorbStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosabsorb"
    ENTRY_TAG_PREFIX = "aosabsorb:"

    timeframe = "1h"
