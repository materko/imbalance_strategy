"""AOS 060 Overnight Reversal Research 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosOvnRevStrategy"]


class AosOvnRevStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosovnrev"
    ENTRY_TAG_PREFIX = "aosovnrev:"

    timeframe = "15m"
