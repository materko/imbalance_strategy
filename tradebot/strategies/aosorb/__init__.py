"""AOS 008 Opening Range Pro 1.0 — prvé prerazenie rozsahu 9:30–9:45 New York zavretím (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosOrbConfig
from .engine import AosOrbEngine
from .hyperopt import AosOrbHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosorb",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Momentum",
    title="AOS 008 Opening Range Pro 1.0",
    config_cls=AosOrbConfig,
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
    engine_factory=AosOrbEngine,
    freqtrade_class="AosOrbStrategy",
    multicharts_class="AosOrbSignal",
    multicharts_template="AosOrb_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosOrbHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosOrbConfig", "AosOrbEngine", "CONFIG_DIR"]
