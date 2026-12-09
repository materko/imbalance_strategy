"""FLASH TRIGGER ORB 1.0 (MGC) — tá istá logika ako `flashorb`, vlastné profily na MGC.

Variant existuje, aby stratégia bola vo webapp aj v priečinku svojho trhu a smernica ju testovala na MGC
(zadanie týždňa 31. 10. 2026: všetky roboquant stratégie na MNQ, ES a MGC); engine, parametre aj kresby sú predlohy.
"""

from __future__ import annotations

from dataclasses import replace

from ..flashorb import SPEC as BASE_SPEC
from .config import CONFIG_DIR, FlashorbMgcConfig

SPEC = replace(
    BASE_SPEC,
    key="flashorbmgc",
    web_market="ZLATO",
    style="TRENDOVÉ",
    title="FLASH TRIGGER ORB 1.0 (MGC)",
    config_cls=FlashorbMgcConfig,
    profile_dir=CONFIG_DIR,
    default_profile="ZAKLAD_MGC",
    market="MGC",
    logic_of="flashorb",  # engine a čítanie polí má predloha
    freqtrade_class="FlashorbMgcStrategy",
    multicharts_class="FlashorbMgcSignal",
    multicharts_template="FlashorbMgc_Signal.py",
)

__all__ = ["SPEC", "FlashorbMgcConfig", "CONFIG_DIR"]
