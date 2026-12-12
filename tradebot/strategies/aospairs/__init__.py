"""AOS 040 Pairs Spread Signal Pro 1.0 — keď sa Z-score pomeru ceny k referenčnému trhu (30 sviečok) vráti nad −2 (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..aosdonchian.ref import RefFeeder
from ..base import StrategySpec
from .config import CONFIG_DIR, AosPairsConfig
from .engine import AosPairsEngine
from .hyperopt import AosPairsHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aospairs",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Intermarket",
    title="AOS 040 Pairs Spread Signal Pro 1.0",
    config_cls=AosPairsConfig,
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
    engine_factory=AosPairsEngine,
    freqtrade_class="AosPairsStrategy",
    multicharts_class="AosPairsSignal",
    multicharts_template="AosPairs_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosPairsHyperopt,
    informative_tfs=None,
    htf_feeder=RefFeeder,
)

__all__ = ["SPEC", "AosPairsConfig", "AosPairsEngine", "CONFIG_DIR"]
