"""AOS Average Price Trend Pro 1.0 — cross, pullback a momentum cross ceny cez priemer (OHLC/4, SMA 20), 4h (používateľ 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosAptConfig
from .engine import AosAptEngine
from .hyperopt import AosAptHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosapt",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Trend Following",
    title="AOS Average Price Trend Pro 1.0",
    config_cls=AosAptConfig,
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
    default_timeframe="4h",
    engine_factory=AosAptEngine,
    freqtrade_class="AosAptStrategy",
    multicharts_class="AosAptSignal",
    multicharts_template="AosApt_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosAptHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosAptConfig", "AosAptEngine", "CONFIG_DIR"]
