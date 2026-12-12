"""AOS 026 Engulfing Reversal Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosEngulfStrategy"]


class AosEngulfStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosengulf"
    ENTRY_TAG_PREFIX = "aosengulf:"

    timeframe = "1h"
