"""ORB GAP & GO 1.0 — 30-min OR, prvý prieraz zavretím 15m v smere gapu a tela OR, stop v strede OR, RR 0,33.

Zadanie používateľa 3. 11. 2026 („najlepšia stratégia na ORB, sústreď sa na win rate, RR a profit factor“, MNQ).
Pravidlá a defaulty z výskumu na MNQ 1m 2019–2026 (`docs/VYSKUM.md`). Pine predlohu nemá.
"""

from __future__ import annotations

from . import drawing as _drawing  # noqa: F401  — registrácia druhov kresieb musí byť prvá
from ..base import StrategySpec
from .config import CONFIG_DIR, OrbGapConfig
from .engine import OrbGapEngine
from .hyperopt import OrbGapHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="orbgap",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    title="ORB GAP & GO 1.0",
    config_cls=OrbGapConfig,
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
    engine_factory=OrbGapEngine,
    freqtrade_class="OrbGapStrategy",
    multicharts_class="OrbGapSignal",
    multicharts_template="OrbGap_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=OrbGapHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "OrbGapConfig", "OrbGapEngine", "CONFIG_DIR"]
