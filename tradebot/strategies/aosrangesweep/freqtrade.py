"""AOS 020 Range Liquidity Sweep Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosRangeSweepStrategy"]


class AosRangeSweepStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosrangesweep"
    ENTRY_TAG_PREFIX = "aosrangesweep:"

    timeframe = "1h"
