"""AOS 057 First Half Hour Momentum Research 1.0 — znamienko výnosu od predošlého zavretia 16:00 do 10:00 New York určí smer obchodu v poslednej polhodine 15:30–16:00. (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosFirstHalfConfig
from .engine import AosFirstHalfEngine
from .hyperopt import AosFirstHalfHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosfirsthalf",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Momentum",
    title="AOS 057 First Half Hour Momentum Research 1.0",
    config_cls=AosFirstHalfConfig,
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
    default_timeframe="15m",
    engine_factory=AosFirstHalfEngine,
    freqtrade_class="AosFirstHalfStrategy",
    multicharts_class="AosFirstHalfSignal",
    multicharts_template="AosFirstHalf_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosFirstHalfHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosFirstHalfConfig", "AosFirstHalfEngine", "CONFIG_DIR"]
