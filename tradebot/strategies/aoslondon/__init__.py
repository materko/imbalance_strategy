"""AOS 033 London Sweep Pro 1.0 — keď cena po otvorení Londýna (8:00–11:00) prerazí nočné minimum 0:00–8:00 a zavrie späť nad ním (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosLondonConfig
from .engine import AosLondonEngine
from .hyperopt import AosLondonHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aoslondon",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Session & Time",
    title="AOS 033 London Sweep Pro 1.0",
    config_cls=AosLondonConfig,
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
    engine_factory=AosLondonEngine,
    freqtrade_class="AosLondonStrategy",
    multicharts_class="AosLondonSignal",
    multicharts_template="AosLondon_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosLondonHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosLondonConfig", "AosLondonEngine", "CONFIG_DIR"]
