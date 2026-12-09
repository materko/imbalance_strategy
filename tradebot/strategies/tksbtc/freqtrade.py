"""TKS 1.0 (BTC) vo Freqtrade — tie isté signály ako `TksStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..tks.freqtrade import TksStrategy

__all__ = ["TksBtcStrategy"]


class TksBtcStrategy(TksStrategy):
    STRATEGY_KEY = "tksbtc"
    ENTRY_TAG_PREFIX = "tksbtc:"

    timeframe = "3m"
