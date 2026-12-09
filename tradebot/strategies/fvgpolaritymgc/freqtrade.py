"""FVG POLARITY (MGC) vo Freqtrade — tie isté signály ako `FvgPolarityStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..fvgpolarity.freqtrade import FvgPolarityStrategy

__all__ = ["FvgPolarityMgcStrategy"]


class FvgPolarityMgcStrategy(FvgPolarityStrategy):
    STRATEGY_KEY = "fvgpolaritymgc"
    ENTRY_TAG_PREFIX = "fvgpolaritymgc:"

    timeframe = "3m"
