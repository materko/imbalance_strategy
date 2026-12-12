"""AOS 034 NY Reversal Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosNyRevStrategy"]


class AosNyRevStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosnyrev"
    ENTRY_TAG_PREFIX = "aosnyrev:"

    timeframe = "5m"
