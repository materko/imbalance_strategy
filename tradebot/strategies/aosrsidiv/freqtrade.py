"""AOS 022 RSI Divergence Pro 1.0 vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["AosRsiDivStrategy"]


class AosRsiDivStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "aosrsidiv"
    ENTRY_TAG_PREFIX = "aosrsidiv:"

    timeframe = "1h"
