"""AOS 036 Power Hour Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosPowerHourStrategy"]


class AosPowerHourStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aospowerhour"
    ENTRY_TAG_PREFIX = "aospowerhour:"

    timeframe = "5m"
