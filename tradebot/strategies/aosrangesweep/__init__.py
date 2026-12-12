"""AOS 020 Range Liquidity Sweep Pro 1.0 — keď cena prepichne minimum rozsahu 20 sviečok aspoň o 2 ticky a zavrie späť dnu (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosRangeSweepConfig
from .engine import AosRangeSweepEngine
from .hyperopt import AosRangeSweepHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosrangesweep",
    web_market="NASDAQ",
    style="RANGEOVÉ",
    druh="Mean Reversion",
    title="AOS 020 Range Liquidity Sweep Pro 1.0",
    config_cls=AosRangeSweepConfig,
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
    engine_factory=AosRangeSweepEngine,
    freqtrade_class="AosRangeSweepStrategy",
    multicharts_class="AosRangeSweepSignal",
    multicharts_template="AosRangeSweep_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosRangeSweepHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosRangeSweepConfig", "AosRangeSweepEngine", "CONFIG_DIR"]
