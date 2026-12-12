"""AOS 046 Opening Volatility Pro 1.0 — keď sviečka s rozsahom nad 1,5 ATR zavrie nad rozsahom 9:30–9:45 New York (do 11:00) (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosOpenVolConfig
from .engine import AosOpenVolEngine
from .hyperopt import AosOpenVolHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosopenvol",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Volatility",
    title="AOS 046 Opening Volatility Pro 1.0",
    config_cls=AosOpenVolConfig,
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
    engine_factory=AosOpenVolEngine,
    freqtrade_class="AosOpenVolStrategy",
    multicharts_class="AosOpenVolSignal",
    multicharts_template="AosOpenVol_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosOpenVolHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosOpenVolConfig", "AosOpenVolEngine", "CONFIG_DIR"]
