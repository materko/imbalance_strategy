"""AOS 061 Volatility ORB Research 1.0 — keď cena po otvorení 9:30 New York zavrie nad prahom open × e^(σ) (σ = denná odchýlka výnosov 20 dní), kúpi sa a o 16:00 predá; pod dolným prahom short. (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosVolOrbConfig
from .engine import AosVolOrbEngine
from .hyperopt import AosVolOrbHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aosvolorb",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Volatility",
    title="AOS 061 Volatility ORB Research 1.0",
    config_cls=AosVolOrbConfig,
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
    engine_factory=AosVolOrbEngine,
    freqtrade_class="AosVolOrbStrategy",
    multicharts_class="AosVolOrbSignal",
    multicharts_template="AosVolOrb_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosVolOrbHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosVolOrbConfig", "AosVolOrbEngine", "CONFIG_DIR"]
