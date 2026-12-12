"""AOS 039 NVDA Lead Pro 1.0 — keď NVDA za 30 sviečok prekročí rast 0,5 % a trh sám rastie (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..aosdonchian.ref import RefFeeder
from ..base import StrategySpec
from .config import CONFIG_DIR, AosNvdaLeadConfig
from .engine import AosNvdaLeadEngine
from .hyperopt import AosNvdaLeadHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosnvdalead",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Intermarket",
    title="AOS 039 NVDA Lead Pro 1.0",
    config_cls=AosNvdaLeadConfig,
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
    engine_factory=AosNvdaLeadEngine,
    freqtrade_class="AosNvdaLeadStrategy",
    multicharts_class="AosNvdaLeadSignal",
    multicharts_template="AosNvdaLead_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosNvdaLeadHyperopt,
    informative_tfs=None,
    htf_feeder=RefFeeder,
)

__all__ = ["SPEC", "AosNvdaLeadConfig", "AosNvdaLeadEngine", "CONFIG_DIR"]
