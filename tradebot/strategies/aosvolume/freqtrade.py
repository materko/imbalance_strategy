"""AOS 010 Volume Momentum Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosVolumeStrategy"]


class AosVolumeStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosvolume"
    ENTRY_TAG_PREFIX = "aosvolume:"

    timeframe = "1h"
