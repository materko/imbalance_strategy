"""Liquidity vo Freqtrade — nad generickým adaptérom nič navyše.

Shim pre resolver vygeneruje `tradebot.adapters.freqtrade.shims` (`deploy/freqtrade/user_data/strategies/`).
TF likvidity si engine skladá z barov grafu sám (predhistóriu dostane seedom).
"""

from __future__ import annotations

from tradebot.adapters.freqtrade.base import TradebotStrategyBase

__all__ = ["LiquidityStrategy"]


class LiquidityStrategy(TradebotStrategyBase):
    STRATEGY_KEY = "liquidity"
    ENTRY_TAG_PREFIX = "liquidity:"

    timeframe = "5m"

    def _after_profile(self) -> None:
        self.can_short = bool(self.tb_cfg.allow_short) and self.config.get("trading_mode", "spot") != "spot"
