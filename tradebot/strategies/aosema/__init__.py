"""AOS 003 EMA Trend Pro 1.1 — cross, pullback, retest a cross dvoch EMA (katalóg AOS, 11. 12. 2026).

Pine predloha `EMA_Trend_Pro_SK_v1_1.pine` je len lokálne. Engine (`TrendLineEngine`) zdieľa AOS 004 VWAP Trend Pro.
"""

from __future__ import annotations

from . import drawing as _drawing  # noqa: F401  — registrácia druhov kresieb musí byť prvá
from ..base import StrategySpec
from .config import CONFIG_DIR, AosEmaConfig
from .engine import AosEmaEngine
from .hyperopt import AosEmaHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosema",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Trend Following",
    title="AOS 003 EMA Trend Pro 1.1",
    config_cls=AosEmaConfig,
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
    engine_factory=AosEmaEngine,
    freqtrade_class="AosEmaStrategy",
    multicharts_class="AosEmaSignal",
    multicharts_template="AosEma_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosEmaHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosEmaConfig", "AosEmaEngine", "CONFIG_DIR"]
