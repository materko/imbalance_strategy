"""AOS 035 Overnight Drift Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosOvernightStrategy"]


class AosOvernightStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosovernight"
    ENTRY_TAG_PREFIX = "aosovernight:"

    timeframe = "15m"
