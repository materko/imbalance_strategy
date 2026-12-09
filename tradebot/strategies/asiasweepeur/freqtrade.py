"""ASIA SWEEP 1.0 (6E) vo Freqtrade — tie isté signály ako `AsiaSweepStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..asiasweep.freqtrade import AsiaSweepStrategy

__all__ = ["AsiaSweepEurStrategy"]


class AsiaSweepEurStrategy(AsiaSweepStrategy):
    STRATEGY_KEY = "asiasweepeur"
    ENTRY_TAG_PREFIX = "asiasweepeur:"

    timeframe = "5m"
