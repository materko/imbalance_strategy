"""AOS 030 CVD Proxy Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosCvdStrategy"]


class AosCvdStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aoscvd"
    ENTRY_TAG_PREFIX = "aoscvd:"

    timeframe = "1h"
