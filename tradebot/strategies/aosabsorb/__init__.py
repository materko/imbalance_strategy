"""AOS 029 Absorption Proxy Pro 1.0 — keď rastová sviečka s 2× priemerným objemom a kladnou deltou urobí nové minimum, predaj bol pohltený — vstúpi sa long so stopom za sviečku; short zrkadlovo. (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosAbsorbConfig
from .engine import AosAbsorbEngine
from .hyperopt import AosAbsorbHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosabsorb",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Order Flow",
    title="AOS 029 Absorption Proxy Pro 1.0",
    config_cls=AosAbsorbConfig,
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
    engine_factory=AosAbsorbEngine,
    freqtrade_class="AosAbsorbStrategy",
    multicharts_class="AosAbsorbSignal",
    multicharts_template="AosAbsorb_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosAbsorbHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosAbsorbConfig", "AosAbsorbEngine", "CONFIG_DIR"]
