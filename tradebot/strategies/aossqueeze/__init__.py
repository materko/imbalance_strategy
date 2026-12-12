"""AOS 009 Volatility Squeeze Pro 1.0 — keď Bollingerove pásma vyjdú z Keltnerovho kanála (koniec squeeze) a do 5 sviečok cena zavrie mimo pásma (katalóg AOS, 12. 12. 2026). Pine predloha je len lokálne."""

from __future__ import annotations

from ..aosema import drawing as _drawing  # noqa: F401  — spoločné druhy kresieb AOS
from ..base import StrategySpec
from .config import CONFIG_DIR, AosSqueezeConfig
from .engine import AosSqueezeEngine
from .hyperopt import AosSqueezeHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="aossqueeze",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    druh="Momentum",
    title="AOS 009 Volatility Squeeze Pro 1.0",
    config_cls=AosSqueezeConfig,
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
    engine_factory=AosSqueezeEngine,
    freqtrade_class="AosSqueezeStrategy",
    multicharts_class="AosSqueezeSignal",
    multicharts_template="AosSqueeze_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=AosSqueezeHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "AosSqueezeConfig", "AosSqueezeEngine", "CONFIG_DIR"]
