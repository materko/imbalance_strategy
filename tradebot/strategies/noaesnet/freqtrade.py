"""NOA 1.0 ES (C# jadro) vo Freqtrade.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..noaes.freqtrade import NoaEsStrategy

__all__ = ["NoaEsNetStrategy"]


class NoaEsNetStrategy(NoaEsStrategy):
    STRATEGY_KEY = "noaesnet"
    ENTRY_TAG_PREFIX = "noaesnet:"

    timeframe = "5m"
