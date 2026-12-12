"""AOS 037 NQ ES Relative Strength Pro 1.0 — keď trh za 30 sviečok rastie o 0,2 % viac než referenčný (NQ proti ES) a sám rastie (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..aosdonchian.ref import RefFeeder
from ..base import StrategySpec
from .config import CONFIG_DIR, AosRelStrConfig
from .engine import AosRelStrEngine
from .hyperopt import AosRelStrHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosrelstr",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Intermarket",
    title="AOS 037 NQ ES Relative Strength Pro 1.0",
    config_cls=AosRelStrConfig,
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
    engine_factory=AosRelStrEngine,
    freqtrade_class="AosRelStrStrategy",
    multicharts_class="AosRelStrSignal",
    multicharts_template="AosRelStr_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosRelStrHyperopt,
    informative_tfs=None,
    htf_feeder=RefFeeder,
)

__all__ = ["SPEC", "AosRelStrConfig", "AosRelStrEngine", "CONFIG_DIR"]
