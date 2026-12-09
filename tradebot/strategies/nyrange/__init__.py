"""NY RANGE 1.0 (Pine „NY Channel Breakout“, NY-CH) — prieraz kanála z pivotov po otvorení New Yorku.

Zadanie používateľa 16. 11. 2026: Pine skript „NY Channel Breakout“ pod menom RANGE (kľúč `range` nesie Range
Breakout, preto `nyrange`). Pine zdroj sa do repozitára nekladie (len na vyžiadanie).
"""

from __future__ import annotations

from . import drawing as _drawing  # noqa: F401  — registrácia druhov kresieb musí byť prvá
from ..base import StrategySpec
from .config import CONFIG_DIR, NyRangeConfig
from .engine import NyRangeEngine
from .hyperopt import NyRangeHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    key="nyrange",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    title="NY RANGE 1.0 (kanál)",
    config_cls=NyRangeConfig,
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
    default_timeframe="1m",
    engine_factory=NyRangeEngine,
    freqtrade_class="NyRangeStrategy",
    multicharts_class="NyRangeSignal",
    multicharts_template="NyRange_Signal.py",
    fixed_size_field="fixedQty",
    risk_field="riskDollar",
    hyperopt_cls=NyRangeHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "NyRangeConfig", "NyRangeEngine", "CONFIG_DIR"]
