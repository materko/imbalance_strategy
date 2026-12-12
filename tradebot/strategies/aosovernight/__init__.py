"""AOS 035 Overnight Drift Pro 1.0 — na prvej sviečke okna 18:00–20:00 New York sa vstúpi v smere ceny proti EMA 20 (nad ňou long, pod ňou short) so stopom za sviečku. (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosOvernightConfig
from .engine import AosOvernightEngine
from .hyperopt import AosOvernightHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosovernight",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Session & Time",
    title="AOS 035 Overnight Drift Pro 1.0",
    config_cls=AosOvernightConfig,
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
    engine_factory=AosOvernightEngine,
    freqtrade_class="AosOvernightStrategy",
    multicharts_class="AosOvernightSignal",
    multicharts_template="AosOvernight_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosOvernightHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosOvernightConfig", "AosOvernightEngine", "CONFIG_DIR"]
