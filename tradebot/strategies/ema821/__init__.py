"""EMA 8 / 21 CROSS 1.0 — zavretie 15m sviečky cez EMA 8, stop na EMA 21, cieľ 2 R.

Zadanie používateľa 25. 11. 2026. Pine predlohu nemá.
"""

from __future__ import annotations

from . import drawing as _drawing  # noqa: F401  — registrácia druhov kresieb musí byť prvá
from ..base import StrategySpec
from .config import CONFIG_DIR, Ema821Config
from .engine import Ema821Engine
from .hyperopt import Ema821Hyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="ema821",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    title="EMA 8 / 21 CROSS 1.0",
    config_cls=Ema821Config,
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
    engine_factory=Ema821Engine,
    freqtrade_class="Ema821Strategy",
    multicharts_class="Ema821Signal",
    multicharts_template="Ema821_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=Ema821Hyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "Ema821Config", "Ema821Engine", "CONFIG_DIR"]
