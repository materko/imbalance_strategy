"""Naked POC & MSS vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
Profil sa počíta z barov grafu.
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["NakedPocStrategy"]


class NakedPocStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "nakedpoc"
    ENTRY_TAG_PREFIX = "np:"

    timeframe = "5m"

    def _after_profile(self) -> None:
        self.can_short = bool(self.tb_cfg.allowShort) and self.config.get("trading_mode", "spot") != "spot"
