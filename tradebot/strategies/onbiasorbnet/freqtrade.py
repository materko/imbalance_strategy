"""Overnight Bias ORB (C# jadro) vo Freqtrade — tie isté signály ako `OnBiasOrbStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..onbiasorb.freqtrade import OnBiasOrbStrategy

__all__ = ["OnBiasOrbNetStrategy"]


class OnBiasOrbNetStrategy(OnBiasOrbStrategy):
    STRATEGY_KEY = "onbiasorbnet"
    ENTRY_TAG_PREFIX = "onbiasorbnet:"

    timeframe = "15m"
