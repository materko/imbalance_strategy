"""ORB 15/5 1.0 (C# jadro) — `orb15` s jadrom v C#, aby bežala naživo v NinjaTraderi 8 a MetaTraderi 5.

Logika je prepis `tradebot/strategies/orb15` do C# (`tradebot/strategies/orb15/ports/csharp`, kľúč `orb15net`; ten istý
`Orb15Engine` ako `mtkorbnet`) s obalmi vstupov a veľkosti pozície z `EntryLayers`. Prepis dostala po 🟡 v kroku 10
SMERNICE V2 (hypotéza `legacy-orb15`, profil `PRESIEL_SMERNICAMI_ORB_15_5_MNQ_1`, MNQ 15m; 7. 12. 2026).
Zhodu s Python predlohou `orb15` bar po bare stráži `parity.json` tohto balíka (`tester/tests/test_csharp_parity_packages.py`).
"""

from __future__ import annotations

from dataclasses import replace

from tradebot.adapters.csharp.engine import csharp_engine_factory
from tradebot.core.paths import STRATEGIES_DIR

from ..orb15 import SPEC as BASE_SPEC
from .config import CONFIG_DIR, Orb15NetConfig

#: Kľúč C# enginu — `[TradeBotEngine("orb15net", ...)]`.
CSHARP_KEY = "orb15net"

SPEC = replace(
    BASE_SPEC,
    key="orb15net",
    web_market="NASDAQ",
    style="TRENDOVÉ",
    base_key="orb15",
    roll_adjusted=True,   # C# port prenásobí stav pri rolle ako predloha (U5.2)
    title="ORB 15/5 1.0 (C# jadro)",
    config_cls=Orb15NetConfig,
    profile_dir=CONFIG_DIR,
    default_profile="ZAKLAD_MNQ",
    engine_factory=csharp_engine_factory(CSHARP_KEY),
    csharp_dir=STRATEGIES_DIR / "orb15" / "ports" / "csharp",
    logic_of=None,
    freqtrade_class="Orb15NetStrategy",
    multicharts_class="Orb15NetSignal",
    multicharts_template="Orb15Net_Signal.py",
)

__all__ = ["SPEC", "CSHARP_KEY", "Orb15NetConfig", "CONFIG_DIR"]
