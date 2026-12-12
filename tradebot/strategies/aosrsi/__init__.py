"""AOS 002 RSI Momentum Pro 1.1 — RSI cez 50, stop ATR, RSI trailing a ochrana zisku (katalóg AOS, 11. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosRsiConfig
from .engine import AosRsiEngine
from .hyperopt import AosRsiHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosrsi",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Momentum",
    title="AOS 002 RSI Momentum Pro 1.1",
    config_cls=AosRsiConfig,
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
    engine_factory=AosRsiEngine,
    freqtrade_class="AosRsiStrategy",
    multicharts_class="AosRsiSignal",
    multicharts_template="AosRsi_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosRsiHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosRsiConfig", "AosRsiEngine", "CONFIG_DIR"]
