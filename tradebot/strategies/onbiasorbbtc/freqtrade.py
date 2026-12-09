"""Overnight Bias ORB (BTC) vo Freqtrade — tie isté signály ako `OnBiasOrbStrategy`.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
"""

from __future__ import annotations

from ..onbiasorb.freqtrade import OnBiasOrbStrategy

__all__ = ["OnBiasOrbBtcStrategy"]


class OnBiasOrbBtcStrategy(OnBiasOrbStrategy):
    STRATEGY_KEY = "onbiasorbbtc"
    ENTRY_TAG_PREFIX = "onbiasorbbtc:"

    timeframe = "15m"
