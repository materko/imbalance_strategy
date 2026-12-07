"""`OnBiasOrbNetConfig` — tie isté parametre ako `onbiasorb`; číta ich C# jadro (`tradebot/strategies/onbiasorb/ports/csharp`).

Vlastná trieda existuje len preto, že registry hľadá stratégiu podľa triedy configu (`spec_for_config`).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..onbiasorb.config import OnBiasOrbConfig

__all__ = ["OnBiasOrbNetConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class OnBiasOrbNetConfig(OnBiasOrbConfig):
    """Config Overnight Bias ORB (C# jadro) — polia, defaulty a kontroly dedí z predlohy."""
