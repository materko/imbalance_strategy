"""AOS 031 Volume Exhaustion Pro 1.0 — keď po klesajúcej sviečke s 2× priemerným objemom príde sviečka s nízkym objemom, ktorá zavrie nad jej maximom (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosVolExhConfig
from .engine import AosVolExhEngine
from .hyperopt import AosVolExhHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosvolexh",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Order Flow",
    title="AOS 031 Volume Exhaustion Pro 1.0",
    config_cls=AosVolExhConfig,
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
    engine_factory=AosVolExhEngine,
    freqtrade_class="AosVolExhStrategy",
    multicharts_class="AosVolExhSignal",
    multicharts_template="AosVolExh_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosVolExhHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosVolExhConfig", "AosVolExhEngine", "CONFIG_DIR"]
