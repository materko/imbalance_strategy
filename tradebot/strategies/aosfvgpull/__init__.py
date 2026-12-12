"""AOS 053 FVG Pullback Pro 1.0 — keď sa cena nad EMA 50 vráti do poslednej býčej medzery (FVG) a zavrie nad ňou (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosFvgPullConfig
from .engine import AosFvgPullEngine
from .hyperopt import AosFvgPullHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosfvgpull",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Pullback",
    title="AOS 053 FVG Pullback Pro 1.0",
    config_cls=AosFvgPullConfig,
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
    engine_factory=AosFvgPullEngine,
    freqtrade_class="AosFvgPullStrategy",
    multicharts_class="AosFvgPullSignal",
    multicharts_template="AosFvgPull_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosFvgPullHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosFvgPullConfig", "AosFvgPullEngine", "CONFIG_DIR"]
