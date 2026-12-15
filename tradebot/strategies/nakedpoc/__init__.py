"""Naked POC & MSS Pro v2.1 SK — port Pine skriptu používateľa (11. 12. 2026), čistá stratégia bez ladenia.

Naked POC z footprintu vyššieho TF (zrelý po `minDays` dňoch), po dotyku sa čaká na prerazenie štruktúry
(A interné, B externé, C interné so silnou sviečkou) a vstupuje sa na zavretí; stop za extrém reakcie.
Pine zdroj ostáva u používateľa (Pine nejde do repozitára).
"""

from __future__ import annotations

from . import drawing as _drawing  # noqa: F401  — registrácia druhov kresieb musí byť prvá
from ..base import StrategySpec
from .config import CONFIG_DIR, NakedPocConfig, PocTF, SizingMode, SlMode
from .engine import NakedPocEngine
from .hyperopt import NakedPocHyperopt
from .meta import FEATURES, INTENTIONAL_DEFAULT_DIFFS, KIND_TITLES, LAYERS, PARAM_NOTES, REMOVED_INPUTS
from .params import GROUPS, PARAMS

SPEC = StrategySpec(
    inert_inputs=frozenset({"pctRisk"}),  # Pine riziko v % equity — engine equity nevidí, veľkosť je z riskDollar
    key="nakedpoc",
    web_market="NASDAQ",
    style="RANGEOVÉ",
    druh="Mean Reversion",
    prior_session=True,
    roll_adjusted=True,   # SMERNICA V2 U5.2 bod 4: stav naprieč dňami × skok pri rolle
    title="Naked POC & MSS Pro v2.1 SK",
    config_cls=NakedPocConfig,
    profile_dir=CONFIG_DIR,
    default_profile="ZAKLAD_MNQ",
    market="MNQ",   # POC z tickov NQ a profil len pre MNQ (SMERNICA V2, krok 3a bod 8)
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
    default_timeframe="5m",
    engine_factory=NakedPocEngine,
    freqtrade_class="NakedPocStrategy",
    multicharts_class="NakedPocSignal",
    multicharts_template="NakedPoc_Signal.py",
    risk_field="riskDollar",
    hyperopt_cls=NakedPocHyperopt,
    informative_tfs=None,
    htf_feeder=None,
)

__all__ = ["SPEC", "NakedPocConfig", "NakedPocEngine", "PocTF", "SlMode", "SizingMode", "CONFIG_DIR"]
