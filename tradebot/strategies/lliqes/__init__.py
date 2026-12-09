"""LONDON LIQUIDITY IFVG 1.0 (ES) — tá istá logika ako `lliq`, vlastné profily na ES.

Variant existuje, aby stratégia bola vo webapp aj v priečinku svojho trhu a smernica ju testovala na ES
(zadanie týždňa 31. 10. 2026: všetky roboquant stratégie na MNQ, ES a MGC); engine, parametre aj kresby sú predlohy.
"""

from __future__ import annotations

from dataclasses import replace

from ..lliq import SPEC as BASE_SPEC
from .config import CONFIG_DIR, LliqEsConfig

SPEC = replace(
    BASE_SPEC,
    key="lliqes",
    web_market="S&P 500",
    style="RANGEOVÉ",
    title="LONDON LIQUIDITY IFVG 1.0 (ES)",
    config_cls=LliqEsConfig,
    profile_dir=CONFIG_DIR,
    default_profile="ZAKLAD_ES",
    market="ES",
    logic_of="lliq",  # engine a čítanie polí má predloha
    freqtrade_class="LliqEsStrategy",
    multicharts_class="LliqEsSignal",
    multicharts_template="LliqEs_Signal.py",
)

__all__ = ["SPEC", "LliqEsConfig", "CONFIG_DIR"]
