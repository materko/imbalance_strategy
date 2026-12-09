"""IVB 1.0 (MGC) vo Freqtrade — tie isté signály ako `IvbStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..ivb.freqtrade import IvbStrategy

__all__ = ["IvbMgcStrategy"]


class IvbMgcStrategy(IvbStrategy):
    STRATEGY_KEY = "ivbmgc"
    ENTRY_TAG_PREFIX = "ivbmgc:"

    timeframe = "5m"
