"""FLASH TRIGGER ORB 1.0 (MGC) vo Freqtrade — tie isté signály ako `FlashorbStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..flashorb.freqtrade import FlashorbStrategy

__all__ = ["FlashorbMgcStrategy"]


class FlashorbMgcStrategy(FlashorbStrategy):
    STRATEGY_KEY = "flashorbmgc"
    ENTRY_TAG_PREFIX = "flashorbmgc:"

    timeframe = "15m"
