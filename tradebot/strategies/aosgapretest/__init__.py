"""AOS 051 Gap Retest Pro 1.0 — pri gape nahor aspoň 10 bodov sa počas RTH čaká na návrat k otváracej cene; keď sviečka na ňu siahne a zavrie nad ňou (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosGapRetestConfig
from .engine import AosGapRetestEngine
from .hyperopt import AosGapRetestHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosgapretest",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Gap",
    title="AOS 051 Gap Retest Pro 1.0",
    config_cls=AosGapRetestConfig,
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
    engine_factory=AosGapRetestEngine,
    freqtrade_class="AosGapRetestStrategy",
    multicharts_class="AosGapRetestSignal",
    multicharts_template="AosGapRetest_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosGapRetestHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosGapRetestConfig", "AosGapRetestEngine", "CONFIG_DIR"]
