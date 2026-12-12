"""AOS 036 Power Hour Pro 1.0 — keď cena v poslednej hodine New Yorku (15:00–16:00) zavrie nad rozsahom 14:30–15:00 (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosPowerHourConfig
from .engine import AosPowerHourEngine
from .hyperopt import AosPowerHourHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aospowerhour",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Session & Time",
    title="AOS 036 Power Hour Pro 1.0",
    config_cls=AosPowerHourConfig,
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
    engine_factory=AosPowerHourEngine,
    freqtrade_class="AosPowerHourStrategy",
    multicharts_class="AosPowerHourSignal",
    multicharts_template="AosPowerHour_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosPowerHourHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosPowerHourConfig", "AosPowerHourEngine", "CONFIG_DIR"]
