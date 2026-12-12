"""AOS 041 Correlation Divergence Pro 1.0 — keď sú trh a referencia korelované (nad 0,5), referencia sa otočí do rastu a trh za 30 sviečok ešte klesá (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..aosdonchian.ref import RefFeeder
from ..base import StrategySpec
from .config import CONFIG_DIR, AosCorrDivConfig
from .engine import AosCorrDivEngine
from .hyperopt import AosCorrDivHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aoscorrdiv",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Intermarket",
    title="AOS 041 Correlation Divergence Pro 1.0",
    config_cls=AosCorrDivConfig,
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
    engine_factory=AosCorrDivEngine,
    freqtrade_class="AosCorrDivStrategy",
    multicharts_class="AosCorrDivSignal",
    multicharts_template="AosCorrDiv_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosCorrDivHyperopt,
    informative_tfs=None,
    htf_feeder=RefFeeder,
)

__all__ = ["SPEC", "AosCorrDivConfig", "AosCorrDivEngine", "CONFIG_DIR"]
