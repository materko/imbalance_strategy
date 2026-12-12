"""AOS 004 VWAP Trend Pro 1.0 — cross, pullback, retest a cross dvoch ukotvených VWAP (katalóg AOS, 11. 12. 2026).

Pine predloha `VWAP_Trend_Pro_SK_v1_0.pine` je len lokálne; modely A–D sú v `aosema.engine.TrendLineEngine`.
"""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS 003/004
from ..base import StrategySpec
from .config import CONFIG_DIR, AosVwapConfig
from .engine import AosVwapEngine
from .hyperopt import AosVwapHyperopt
from ..aosema.meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosvwap",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Trend Following",
    title="AOS 004 VWAP Trend Pro 1.0",
    config_cls=AosVwapConfig,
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
    default_timeframe="5m",
    engine_factory=AosVwapEngine,
    freqtrade_class="AosVwapStrategy",
    multicharts_class="AosVwapSignal",
    multicharts_template="AosVwap_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosVwapHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosVwapConfig", "AosVwapEngine", "CONFIG_DIR"]
