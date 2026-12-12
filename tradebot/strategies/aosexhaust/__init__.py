"""AOS 024 Trend Exhaustion Pro 1.0 — keď v klesajúcom trende sviečka s rozsahom nad 2 ATR urobí nové minimum a zavrie v hornej tretine (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosExhaustConfig
from .engine import AosExhaustEngine
from .hyperopt import AosExhaustHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosexhaust",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Reversal",
    title="AOS 024 Trend Exhaustion Pro 1.0",
    config_cls=AosExhaustConfig,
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
    engine_factory=AosExhaustEngine,
    freqtrade_class="AosExhaustStrategy",
    multicharts_class="AosExhaustSignal",
    multicharts_template="AosExhaust_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosExhaustHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosExhaustConfig", "AosExhaustEngine", "CONFIG_DIR"]
