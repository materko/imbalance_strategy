"""SIGMA BREAKOUT 1.0 — pásmo šumu z rovnakej minúty za N dní, prieraz zavretím, otáčanie, koniec 16:00.

Prepis Rust stratégie (`rq_sdk`, roboquant.dev Templates), ktorú poslal používateľ 29. 10. 2026; zadanie týždňa 31. 10. 2026.
Pine predlohu nemá.
"""

from __future__ import annotations

from . import drawing as _drawing  # noqa: F401  — registrácia druhov kresieb musí byť prvá
from ..base import StrategySpec
from .config import CONFIG_DIR, SigmaConfig
from .engine import SigmaEngine
from .hyperopt import SigmaHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="sigma",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    prior_session=True,   # číta predošlé dni (SMERNICA V2 U5: skipRoll predvolene zapnutý; 34_A A3)
    roll_adjusted=True,   # stav naprieč dňami prenásobí pri rolle (U5.2, test_rolls_strategies)
    title="SIGMA BREAKOUT 1.0",
    config_cls=SigmaConfig,
    profile_dir=CONFIG_DIR,
    default_profile="ZAKLAD_MNQ",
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
    engine_factory=SigmaEngine,
    freqtrade_class="SigmaStrategy",
    multicharts_class="SigmaSignal",
    multicharts_template="Sigma_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=SigmaHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "SigmaConfig", "SigmaEngine", "CONFIG_DIR"]
