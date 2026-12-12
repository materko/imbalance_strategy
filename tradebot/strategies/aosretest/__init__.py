"""AOS 055 Structure Retest Pro 1.0 — po prerazení maxima 20 sviečok sa čaká na návrat k nemu; keď sviečka naň siahne a zavrie nad ním (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosRetestConfig
from .engine import AosRetestEngine
from .hyperopt import AosRetestHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosretest",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Pullback",
    title="AOS 055 Structure Retest Pro 1.0",
    config_cls=AosRetestConfig,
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
    engine_factory=AosRetestEngine,
    freqtrade_class="AosRetestStrategy",
    multicharts_class="AosRetestSignal",
    multicharts_template="AosRetest_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosRetestHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosRetestConfig", "AosRetestEngine", "CONFIG_DIR"]
