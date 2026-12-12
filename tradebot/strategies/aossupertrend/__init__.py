"""AOS 012 Supertrend Trend Pro 1.0 — keď sa Supertrend (ATR 10, faktor 3) otočí nahor (nadol) (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosSupertrendConfig
from .engine import AosSupertrendEngine
from .hyperopt import AosSupertrendHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aossupertrend",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Trend Following",
    title="AOS 012 Supertrend Trend Pro 1.0",
    config_cls=AosSupertrendConfig,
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
    engine_factory=AosSupertrendEngine,
    freqtrade_class="AosSupertrendStrategy",
    multicharts_class="AosSupertrendSignal",
    multicharts_template="AosSupertrend_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosSupertrendHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosSupertrendConfig", "AosSupertrendEngine", "CONFIG_DIR"]
