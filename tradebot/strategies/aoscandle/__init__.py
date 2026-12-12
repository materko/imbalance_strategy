"""AOS 005 EMA / VWAP Candle Trailing Pro 1.0 — prerazenie EMA alebo VWAP, stop za sviečku a sviečkový trailing (katalóg AOS, 11. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosCandleConfig
from .engine import AosCandleEngine
from .hyperopt import AosCandleHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aoscandle",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Trend Following",
    title="AOS 005 EMA / VWAP Candle Trailing Pro 1.0",
    config_cls=AosCandleConfig,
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
    engine_factory=AosCandleEngine,
    freqtrade_class="AosCandleStrategy",
    multicharts_class="AosCandleSignal",
    multicharts_template="AosCandle_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosCandleHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosCandleConfig", "AosCandleEngine", "CONFIG_DIR"]
