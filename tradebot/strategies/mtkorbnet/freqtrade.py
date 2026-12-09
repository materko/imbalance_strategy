"""MTK ORB MGC (C# jadro) vo Freqtrade — tie isté signály ako `MtkOrbStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..mtkorb.freqtrade import MtkOrbStrategy

__all__ = ["MtkOrbNetStrategy"]


class MtkOrbNetStrategy(MtkOrbStrategy):
    STRATEGY_KEY = "mtkorbnet"
    ENTRY_TAG_PREFIX = "mtkorbnet:"

    timeframe = "5m"
