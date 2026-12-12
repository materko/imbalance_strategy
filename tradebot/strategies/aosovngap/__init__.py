"""AOS 050 Overnight Gap Pro 1.0 — keď prvá sviečka nového obchodného dňa (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosOvnGapConfig
from .engine import AosOvnGapEngine
from .hyperopt import AosOvnGapHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosovngap",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Gap",
    title="AOS 050 Overnight Gap Pro 1.0",
    config_cls=AosOvnGapConfig,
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
    engine_factory=AosOvnGapEngine,
    freqtrade_class="AosOvnGapStrategy",
    multicharts_class="AosOvnGapSignal",
    multicharts_template="AosOvnGap_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosOvnGapHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosOvnGapConfig", "AosOvnGapEngine", "CONFIG_DIR"]
