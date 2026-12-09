"""NOA 1.0 (ES) vo Freqtrade — tie isté signály ako `NoaStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..noa.freqtrade import NoaStrategy

__all__ = ["NoaEsStrategy"]


class NoaEsStrategy(NoaStrategy):
    STRATEGY_KEY = "noaes"
    ENTRY_TAG_PREFIX = "noaes:"

    timeframe = "5m"
