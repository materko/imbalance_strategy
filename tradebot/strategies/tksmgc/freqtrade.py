"""TKS 1.0 (MGC) vo Freqtrade — tie isté signály ako `TksStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..tks.freqtrade import TksStrategy

__all__ = ["TksMgcStrategy"]


class TksMgcStrategy(TksStrategy):
    STRATEGY_KEY = "tksmgc"
    ENTRY_TAG_PREFIX = "tksmgc:"

    timeframe = "3m"
