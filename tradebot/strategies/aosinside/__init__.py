"""AOS 044 Inside Bar Pro 1.0 — keď je predošlá sviečka vnútri tej pred ňou (inside bar) a cena zavrie nad materskou sviečkou (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosInsideConfig
from .engine import AosInsideEngine
from .hyperopt import AosInsideHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosinside",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Volatility",
    title="AOS 044 Inside Bar Pro 1.0",
    config_cls=AosInsideConfig,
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
    engine_factory=AosInsideEngine,
    freqtrade_class="AosInsideStrategy",
    multicharts_class="AosInsideSignal",
    multicharts_template="AosInside_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosInsideHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosInsideConfig", "AosInsideEngine", "CONFIG_DIR"]
