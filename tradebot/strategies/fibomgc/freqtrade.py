"""Fibo 1.0 (MGC) vo Freqtrade — tie isté signály ako `FiboStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..fibo.freqtrade import FiboStrategy

__all__ = ["FiboMgcStrategy"]


class FiboMgcStrategy(FiboStrategy):
    STRATEGY_KEY = "fibomgc"
    ENTRY_TAG_PREFIX = "fibomgc:"

    timeframe = "3m"
