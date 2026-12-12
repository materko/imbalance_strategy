"""AOS 014 ADX DMI Trend Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosAdxStrategy"]


class AosAdxStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosadx"
    ENTRY_TAG_PREFIX = "aosadx:"

    timeframe = "1h"
