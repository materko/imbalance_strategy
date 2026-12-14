"""Overnight Bias ORB (C# jadro) — `onbiasorb` s jadrom v C#, aby bežala naživo v NinjaTraderi 8 a MetaTraderi 5.

Logika je prepis `tradebot/strategies/onbiasorb` do C# (`tradebot/strategies/onbiasorb/ports/csharp`, kľúč `onbiasorbnet`)
s obalmi vstupov a veľkosti pozície z `EntryLayers`. Profil `PRESIEL_SMERNICAMI_Overnight_Bias_ORB_1` je ten, ktorý v SMERNICI V2
dosiahol 🟡 (krok 10, register `legacy-onbiasorb`). Zhodu s Python predlohou bar po bare stráži
`tester/tests/test_csharp_parity_onbiasorb.py`.
"""

from __future__ import annotations

from dataclasses import replace

from tradebot.adapters.csharp.engine import csharp_engine_factory
from tradebot.core.paths import STRATEGIES_DIR

from ..onbiasorb import SPEC as BASE_SPEC
from .config import CONFIG_DIR, OnBiasOrbNetConfig

#: Kľúč C# enginu — `[TradeBotEngine("onbiasorbnet", ...)]`.
CSHARP_KEY = "onbiasorbnet"

SPEC = replace(
    BASE_SPEC,
    key="onbiasorbnet",
    base_key="onbiasorb",
    roll_adjusted=True,   # C# port prenásobí stav pri rolle ako predloha (U5.2)
    title="Overnight Bias ORB (C# jadro)",
    config_cls=OnBiasOrbNetConfig,
    profile_dir=CONFIG_DIR,
    default_profile="ZAKLAD_MNQ",
    engine_factory=csharp_engine_factory(CSHARP_KEY),
    csharp_dir=STRATEGIES_DIR / "onbiasorb" / "ports" / "csharp",
    logic_of=None,
    freqtrade_class="OnBiasOrbNetStrategy",
    multicharts_class="OnBiasOrbNetSignal",
    multicharts_template="OnBiasOrbNet_Signal.py",
)

__all__ = ["SPEC", "CSHARP_KEY", "OnBiasOrbNetConfig", "CONFIG_DIR"]
