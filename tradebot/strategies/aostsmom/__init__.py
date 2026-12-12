"""AOS 062 Time Series Momentum Research 1.0 — na začiatku mesiaca sa drží long, keď trh za posledných 12 dokončených mesiacov zarobil, inak short; smer sa mení len pri zmene znamienka. (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosTsMomConfig
from .engine import AosTsMomEngine
from .hyperopt import AosTsMomHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aostsmom",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Trend Following",
    title="AOS 062 Time Series Momentum Research 1.0",
    config_cls=AosTsMomConfig,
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
    default_timeframe="1d",
    engine_factory=AosTsMomEngine,
    freqtrade_class="AosTsMomStrategy",
    multicharts_class="AosTsMomSignal",
    multicharts_template="AosTsMom_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosTsMomHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosTsMomConfig", "AosTsMomEngine", "CONFIG_DIR"]
