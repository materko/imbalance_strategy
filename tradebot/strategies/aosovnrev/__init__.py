"""AOS 060 Overnight Reversal Research 1.0 — keď trh v noci (16:00 → 9:30 New York) klesol, o 9:30 sa kúpi a o 10:00 predá; po nočnom raste short. (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosOvnRevConfig
from .engine import AosOvnRevEngine
from .hyperopt import AosOvnRevHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosovnrev",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Reversal",
    title="AOS 060 Overnight Reversal Research 1.0",
    config_cls=AosOvnRevConfig,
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
    engine_factory=AosOvnRevEngine,
    freqtrade_class="AosOvnRevStrategy",
    multicharts_class="AosOvnRevSignal",
    multicharts_template="AosOvnRev_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosOvnRevHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosOvnRevConfig", "AosOvnRevEngine", "CONFIG_DIR"]
