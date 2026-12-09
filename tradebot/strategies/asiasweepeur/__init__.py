"""ASIA SWEEP 1.0 (6E) — tá istá logika ako `asiasweep`, vlastné profily na 6E (CME Euro FX futures).

Variant existuje, aby stratégia bola vo webapp aj v priečinku svojho trhu (EURUSD) a smernica ju ladila na 6E odznova (používateľ 15. 11. 2026: EUR sa vracia späť, živé okná London 2:00–5:00 a NY 8:00–11:00 NY, čisté dáta 6E od 2016 — ladenie 2016–2021/9, päť referenčných okien ako čisté overenie);
engine, parametre aj kresby sú predlohy.
"""

from __future__ import annotations

from dataclasses import replace

from ..asiasweep import SPEC as BASE_SPEC
from .config import CONFIG_DIR, AsiaSweepEurConfig

SPEC = replace(
    BASE_SPEC,
    key="asiasweepeur",
    web_market="EURUSD",
    style="RANGEOVÉ",
    title="ASIA SWEEP 1.0 (6E)",
    config_cls=AsiaSweepEurConfig,
    profile_dir=CONFIG_DIR,
    default_profile="ZAKLAD_6E",
    market="6E",
    logic_of="asiasweep",  # engine a čítanie polí má predloha
    freqtrade_class="AsiaSweepEurStrategy",
    multicharts_class="AsiaSweepEurSignal",
    multicharts_template="AsiaSweepEur_Signal.py",
)

__all__ = ["SPEC", "AsiaSweepEurConfig", "CONFIG_DIR"]
