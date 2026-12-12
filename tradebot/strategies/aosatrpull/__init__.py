"""AOS 054 ATR Pullback Pro 1.0 — keď pri stúpajúcej EMA 50 cena klesne 1 ATR pod ňu a zavrie späť nad touto úrovňou (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosAtrPullConfig
from .engine import AosAtrPullEngine
from .hyperopt import AosAtrPullHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosatrpull",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Pullback",
    title="AOS 054 ATR Pullback Pro 1.0",
    config_cls=AosAtrPullConfig,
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
    engine_factory=AosAtrPullEngine,
    freqtrade_class="AosAtrPullStrategy",
    multicharts_class="AosAtrPullSignal",
    multicharts_template="AosAtrPull_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosAtrPullHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosAtrPullConfig", "AosAtrPullEngine", "CONFIG_DIR"]
