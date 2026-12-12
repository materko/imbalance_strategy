"""AOS 042 NR4 Breakout Pro 1.0 — keď má predošlá sviečka najmenší rozsah zo 4 posledných a cena zavrie nad jej maximom (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosNr4Config
from .engine import AosNr4Engine
from .hyperopt import AosNr4Hyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosnr4",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Volatility",
    title="AOS 042 NR4 Breakout Pro 1.0",
    config_cls=AosNr4Config,
    profile_dir=CONFIG_DIR,
    default_profile="ZAKLAD_MNQ",
    market="MNQ",
    pine_path=None,
    pine_input_count=0,
    removed_inputs=REMOVED_INPUTS,
    intentional_default_diffs=INTENTIONAL_DEFAULT_DIFFS,
    param_meta=PARAMS,
    param_groups=GROUPS,
    features=tuple(FEATURES),
    param_notes=PARAM_NOTES,
    layers=LAYERS,
    sl_kind="sl_box",
    tp_kind="tp_box",
    kind_titles=KIND_TITLES,
    default_timeframe="1h",
    engine_factory=AosNr4Engine,
    freqtrade_class="AosNr4Strategy",
    multicharts_class="AosNr4Signal",
    multicharts_template="AosNr4_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosNr4Hyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosNr4Config", "AosNr4Engine", "CONFIG_DIR"]
