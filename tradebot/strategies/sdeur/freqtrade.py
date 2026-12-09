"""SD ZÓNY EURUSD vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["SdEurStrategy"]


class SdEurStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "sdeur"
    ENTRY_TAG_PREFIX = "sdeur:"

    timeframe = "5m"
